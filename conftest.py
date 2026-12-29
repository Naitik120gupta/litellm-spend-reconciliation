"""Put the repo root on sys.path so `recon` and `data` import under pytest."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
