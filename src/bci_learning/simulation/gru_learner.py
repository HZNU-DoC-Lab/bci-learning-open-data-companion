import copy

import numpy as np

CONFIG = {
    "algorithm": "REINFORCE",
    "hidden_units": 64,
    "latent_dimensions": 16,
    "discount": 0.99,
    "optimizer": "Adam",
    "gradient_norm_clip": 5.0,
    "episode_hidden_reset": True,
    "return_baseline": "past episode discounted-return exponential mean; coefficient0.05",
    "exploration": "Gaussian with frozen simulation intent-noise scale; reparameterized sample detached for score-function loss",
    "input": "current target error, last observed action, last observed reward",
    "oracle_W_H_or_desired_action_labels_received": False,
}


def torch_module():
    import torch

    torch.set_num_threads(1)
    return torch


class Learner:
    def __init__(self, dimension, seed, rate, exploration=0.03):
        torch = torch_module()
        self.torch = torch
        self.dimension = dimension
        self.seed = seed
        if (
            dimension not in [2, 4]
            or rate not in [0, 0.001, 0.01, 0.05]
            or exploration <= 0
        ):
            raise ValueError("Original alternative learner configuration required")
        torch.manual_seed(seed)
        self.cell = torch.nn.GRUCell(2 * dimension + 1, 64)
        self.output = torch.nn.Linear(64, 16)
        self.parameters = list(self.cell.parameters()) + list(self.output.parameters())
        self.optimizer = torch.optim.Adam(self.parameters, lr=rate)
        self.rate = rate
        self.exploration = exploration
        self.generator = torch.Generator(device="cpu")
        self.generator.manual_seed(seed + 71031)
        self.baseline = 0.0
        self.episodes = 0
        self.reset()

    def reset(self):
        self.hidden = self.torch.zeros(1, 64)
        self.log_probs = []
        self.rewards = []

    def sample(self, error, last_action, last_reward, noise=None):
        torch = self.torch
        e = np.asarray(error, float)
        a = np.asarray(last_action, float)
        if (
            e.shape != (self.dimension,)
            or a.shape != e.shape
            or not np.isfinite(np.r_[e, a, last_reward]).all()
        ):
            raise ValueError("Observed recurrent input invalid")
        obs = torch.tensor(np.r_[e, a, last_reward], dtype=torch.float32).reshape(1, -1)
        self.hidden = self.cell(obs, self.hidden)
        mean = self.output(self.hidden).squeeze(0)
        if not torch.isfinite(mean).all():
            raise FloatingPointError("Nonfinite recurrent output")
        noise = (
            torch.randn(16, generator=self.generator) * self.exploration
            if noise is None
            else torch.as_tensor(noise, dtype=torch.float32)
        )
        if noise.shape != (16,) or not torch.isfinite(noise).all():
            raise ValueError(
                "Paired GRU exploration must contain16 finite observed disturbances"
            )
        z = (mean.detach() + noise).detach()
        logp = torch.distributions.Normal(mean, self.exploration).log_prob(z).sum()
        self.log_probs.append(logp)
        return z.numpy().astype(float)

    def observe_reward(self, reward):
        if not np.isfinite(reward):
            raise FloatingPointError("Nonfinite actual reward")
        self.rewards.append(float(reward))

    def finish(self):
        if not self.rewards or len(self.rewards) != len(self.log_probs):
            raise ValueError("Actual recurrent action/reward alignment differs")
        discounted = []
        future = 0.0
        for reward in self.rewards[::-1]:
            future = reward + 0.99 * future
            discounted.append(future)
        discounted = discounted[::-1]
        torch = self.torch
        advantages = torch.tensor(discounted, dtype=torch.float32) - self.baseline
        # Past-only baseline, no labels, decoder weights, H or gradients through simulator.
        loss = -(torch.stack(self.log_probs) * advantages).mean()
        if self.rate:
            self.optimizer.zero_grad(set_to_none=True)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(self.parameters, 5.0)
            self.optimizer.step()
        if not all(torch.isfinite(p).all() for p in self.parameters):
            raise FloatingPointError(
                "Alternative recurrent human learner became nonfinite"
            )
        self.baseline = 0.95 * self.baseline + 0.05 * float(np.mean(discounted))
        self.episodes += 1
        value = float(loss.detach())
        self.reset()
        return value

    def state(self):
        if self.log_probs or self.rewards:
            raise ValueError(
                "Native recurrent checkpoint boundary is complete episode; partial graph must not be discarded"
            )
        return {
            "configuration": copy.deepcopy(CONFIG),
            "dimension": self.dimension,
            "seed": self.seed,
            "rate": self.rate,
            "exploration": self.exploration,
            "cell": copy.deepcopy(self.cell.state_dict()),
            "output": copy.deepcopy(self.output.state_dict()),
            "optimizer": copy.deepcopy(self.optimizer.state_dict()),
            "generator": self.generator.get_state().clone(),
            "torch_cpu_rng": self.torch.get_rng_state().clone(),
            "baseline": self.baseline,
            "episodes": self.episodes,
        }

    @classmethod
    def restore(cls, state):
        if state["configuration"] != CONFIG:
            raise ValueError("Frozen recurrent method differs")
        result = cls(
            state["dimension"], state["seed"], state["rate"], state["exploration"]
        )
        result.cell.load_state_dict(state["cell"])
        result.output.load_state_dict(state["output"])
        result.optimizer.load_state_dict(state["optimizer"])
        result.generator.set_state(state["generator"])
        result.torch.set_rng_state(state["torch_cpu_rng"])
        result.baseline = state["baseline"]
        result.episodes = state["episodes"]
        return result


def equal(a, b):
    import torch

    if isinstance(a, torch.Tensor):
        return isinstance(b, torch.Tensor) and torch.equal(a, b)
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(equal(a[k], b[k]) for k in a)
    if isinstance(a, (list, tuple)):
        return len(a) == len(b) and all(equal(x, y) for x, y in zip(a, b))
    return a == b
