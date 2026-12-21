"""Return smoothed speech energy for automatic score ducking."""
import json
import sys
import wave

import librosa
import numpy as np


def envelope(path):
    with wave.open(path) as src:
        samples = np.frombuffer(src.readframes(src.getnframes()), "<i2") / 32768.
    rms = librosa.feature.rms(y=samples, frame_length=2048, hop_length=512)[0]
    return np.convolve(np.clip(rms / .055, 0, 1), np.ones(11) / 11, "same").tolist()


if __name__ == "__main__":
    print(json.dumps(envelope(sys.argv[1])))
