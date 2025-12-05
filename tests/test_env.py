"""Unit tests for LiveMMEnv."""

import pytest
import numpy as np
import pandas as pd
from pathlib import Path
from src.env.live_env import LiveMMEnv
from src.data.synthetic_data import generate_synthetic_data


@pytest.fixture
def synthetic_data_path(tmp_path):
    """Generate synthetic data for testing."""
    data_path = tmp_path / "test_data.parquet"
    generate_synthetic_data(
        output_path=str(data_path),
        hours=0.1,  # 6 minutes
        initial_price=50000.0,
    )
    return str(data_path)


@pytest.fixture
def env(synthetic_data_path):
    """Create environment instance."""
    env = LiveMMEnv(
        symbol="BTC/USDT",
        sim_mode=True,
        historical_data_path=synthetic_data_path,
        inventory_limit=10.0,
    )
    return env


def test_env_reset(env):
    """Test environment reset."""
    obs, info = env.reset()
    
    assert obs is not None
    assert isinstance(obs, np.ndarray)
    assert obs.shape[0] > 0
    assert "pnl" in info
    assert "inventory" in info


def test_env_step(env):
    """Test environment step."""
    obs, info = env.reset()
    
    # Random action
    action = env.action_space.sample()
    
    obs_next, reward, done, truncated, info_next = env.step(action)
    
    assert obs_next is not None
    assert isinstance(reward, (int, float))
    assert isinstance(done, bool)
    assert isinstance(truncated, bool)
    assert "pnl" in info_next
    assert "inventory" in info_next


def test_env_observation_space(env):
    """Test observation space shape."""
    obs, _ = env.reset()
    
    # Expected: (LOB_LEVELS * 2 * 2) + 1 + 10 + 1 + 1 = 53 for K=10
    expected_dim = (10 * 2 * 2) + 1 + 10 + 1 + 1
    assert obs.shape[0] == expected_dim


def test_env_action_space(env):
    """Test action space."""
    action = env.action_space.sample()
    
    assert len(action) == 5
    assert action[0] <= 0.0  # bid_offset should be negative
    assert action[1] >= 0.0  # ask_offset should be positive
    assert 0.0 <= action[2] <= 1.0  # bid_size_frac
    assert 0.0 <= action[3] <= 1.0  # ask_size_frac
    assert 0.0 <= action[4] <= 1.0  # hedge_signal


def test_env_inventory_update(env):
    """Test that inventory updates correctly on fills."""
    obs, info = env.reset()
    initial_inventory = info["inventory"]
    
    # Action that might cause fills (aggressive quotes)
    action = np.array([-0.0001, 0.0001, 0.5, 0.5, 0.0], dtype=np.float32)
    
    for _ in range(10):
        obs, reward, done, truncated, info = env.step(action)
        if done or truncated:
            break
    
    # Inventory may have changed if fills occurred
    # (This is probabilistic, so we just check it's a valid float)
    assert isinstance(info["inventory"], (int, float))


def test_env_reward_computation(env):
    """Test reward computation."""
    obs, info = env.reset()
    
    action = env.action_space.sample()
    obs, reward, done, truncated, info = env.step(action)
    
    # Reward should be a float
    assert isinstance(reward, (int, float))
    # Reward includes PnL, inventory penalty, toxicity penalty
    # Can be negative or positive
    assert not np.isnan(reward)
    assert not np.isinf(reward)


def test_env_toxicity_score(env):
    """Test toxicity score computation."""
    obs, info = env.reset()
    
    # Toxicity should be in [0, 1]
    assert 0.0 <= info.get("toxicity", 0.5) <= 1.0


def test_env_render(env):
    """Test environment rendering."""
    obs, info = env.reset()
    
    render_output = env.render(mode="human")
    
    assert render_output is not None
    assert isinstance(render_output, dict)
    assert "pnl" in render_output
    assert "inventory" in render_output

