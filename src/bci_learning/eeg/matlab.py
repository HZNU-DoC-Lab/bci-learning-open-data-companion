import numpy as np


def mat(path):
    import h5py
    from scipy.io import loadmat

    if not h5py.is_hdf5(path):
        return {
            key: value
            for key, value in loadmat(path, simplify_cells=True).items()
            if not key.startswith("__")
        }

    def read_node(node, file):
        if isinstance(node, h5py.Group):
            return {
                key: read_node(value, file)
                for key, value in node.items()
                if not key.startswith("#")
            }
        values = node[()].T
        if h5py.check_dtype(ref=node.dtype) is not None:
            decoded = [
                read_node(file[ref], file) if ref else None for ref in values.flat
            ]
            if len(decoded) == 1:
                return decoded[0]
            out = np.empty(len(decoded), dtype=object)
            out[:] = decoded
            return out.reshape(values.shape)
        if node.attrs.get("MATLAB_class") == b"char":
            return "".join(chr(int(value)) for value in values.flat if value)
        return values.squeeze()

    with h5py.File(path, "r") as file:
        return read_node(file, file)
