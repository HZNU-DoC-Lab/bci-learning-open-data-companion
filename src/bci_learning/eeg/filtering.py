import numpy as np
from scipy.signal import butter, sosfilt


def eeg_bandpass_250(values, initial_states=None):
    x = np.asarray(values, float)
    if x.ndim != 2 or not np.isfinite(x).all():
        raise ValueError("Expected finite 250 Hz EEG in time-by-channel order")
    outputs = []
    states = []
    for band_index, passband in enumerate([(8, 12), (13, 30)]):
        sos = butter(4, passband, btype="bandpass", fs=250, output="sos")
        zi = (
            np.zeros((len(sos), 2, x.shape[1]))
            if initial_states is None
            else initial_states[band_index]
        )
        filtered, state = sosfilt(sos, x, axis=0, zi=zi)
        outputs.append(filtered)
        states.append(state)
    return outputs, states
