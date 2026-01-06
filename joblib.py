# Minimal joblib shim to support tests when the real `joblib` cannot be imported
# This shim implements dump/load using pickle. Only for test-purpose compatibility.
import pickle

def dump(obj, path):
    with open(path, "wb") as f:
        pickle.dump(obj, f)

def load(path):
    with open(path, "rb") as f:
        return pickle.load(f)
