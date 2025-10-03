import numpy as np

def get_detection_samples(size=10000):
    """
    Detection probability p ~ Beta(89, 11)
    """
    return np.random.beta(89, 11, size=size)

def get_credibility_samples(size=10000):
    """
    Credibility μ ~ Beta(35, 3)
    """
    return np.random.beta(35, 3, size=size)

def get_cost_samples(size=10000):
    """
    Implementation Cost IC% ~ Beta(2, 8) scaled to [0%, 4%]
    """
    return np.random.beta(2, 8, size=size) * 0.04

def get_penalty_samples(size=10000):
    """
    Penalty τ ~ Uniform(0.03, 0.05)
    """
    return np.random.uniform(0.03, 0.05, size=size)
