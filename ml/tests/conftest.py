import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pandas as pd

from sefastack.splitting import split
from sefastack.synthetic import generate_sample


def make_sample_csv(path, n=600, seed=7, symbol="EURUSD"):
    generate_sample(path, n_trades=n, seed=seed, symbol=symbol)
    return path


def load_split(path):
    df = pd.read_csv(path)
    df["time"] = pd.to_datetime(df["time"], format="%Y.%m.%d %H:%M:%S")
    df["exit_time"] = pd.to_datetime(df["exit_time"], format="%Y.%m.%d %H:%M:%S")
    return split(df)
