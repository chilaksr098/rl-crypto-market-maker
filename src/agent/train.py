"""Training script for RL market making agent."""

import argparse
import yaml
from pathlib import Path
from stable_baselines3.common.callbacks import CheckpointCallback, EvalCallback
from stable_baselines3.common.vec_env import DummyVecEnv
from stable_baselines3.common.monitor import Monitor
from stable_baselines3 import PPO
from src.env.live_env import LiveMMEnv
from src.agent.rl_agent import RLAgent
from src.utils.logger import get_logger

logger = get_logger(__name__)


def load_config(config_path: str) -> dict:
    """Load training configuration from YAML file."""
    with open(config_path, "r") as f:
        config = yaml.safe_load(f)
    return config


def create_env(config: dict, rank: int = 0) -> LiveMMEnv:
    """Create environment instance from config."""
    env_kwargs = config.get("env_kwargs", {})
    env = LiveMMEnv(**env_kwargs)
    env = Monitor(env, filename=None, allow_early_resets=True)
    return env


def train_agent(
    config_path: str,
    timesteps: int,
    output_dir: str = "models/rl/",
) -> None:
    """
    Train RL agent with PPO.
    
    Args:
        config_path: Path to PPO config YAML
        timesteps: Total training timesteps
        output_dir: Output directory for checkpoints and final model
    """
    logger.info(f"Loading config from {config_path}")
    config = load_config(config_path)
    
    # Create environment
    logger.info("Creating environment")
    env = create_env(config)
    
    # Create vectorized environment
    vec_env = DummyVecEnv([lambda: create_env(config, rank=i) for i in range(1)])  # Single env for now
    
    # Create model
    logger.info("Initializing PPO model")
    model = PPO(
        "MlpPolicy",
        vec_env,
        learning_rate=config.get("learning_rate", 3e-4),
        n_steps=config.get("n_steps", 2048),
        batch_size=config.get("batch_size", 64),
        n_epochs=config.get("n_epochs", 10),
        gamma=config.get("gamma", 0.99),
        gae_lambda=config.get("gae_lambda", 0.95),
        clip_range=config.get("clip_range", 0.2),
        ent_coef=config.get("ent_coef", 0.01),
        vf_coef=config.get("vf_coef", 0.5),
        max_grad_norm=config.get("max_grad_norm", 0.5),
        tensorboard_log=config.get("tensorboard_log", "./models/rl/logs/"),
        verbose=1,
    )
    
    # Setup callbacks
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)
    
    callbacks = []
    
    # Checkpoint callback
    checkpoint_callback = CheckpointCallback(
        save_freq=config.get("save_freq", 50000),
        save_path=str(output_path / "checkpoints"),
        name_prefix="ppo_mm",
    )
    callbacks.append(checkpoint_callback)
    
    # Evaluation callback
    eval_freq = config.get("eval_freq", 10000)
    if eval_freq > 0:
        eval_env = create_env(config)
        eval_callback = EvalCallback(
            eval_env,
            best_model_save_path=str(output_path / "best"),
            log_path=str(output_path / "eval_logs"),
            eval_freq=eval_freq,
            deterministic=True,
            render=False,
        )
        callbacks.append(eval_callback)
    
    # Train
    logger.info(f"Starting training for {timesteps} timesteps")
    model.learn(
        total_timesteps=timesteps,
        callback=callbacks,
    )
    
    # Save final model
    final_model_path = output_path / "final_model.zip"
    model.save(str(final_model_path))
    logger.info(f"Final model saved to {final_model_path}")
    
    # Save best model if available
    best_model_path = output_path / "best" / "best_model.zip"
    if best_model_path.exists():
        logger.info(f"Best model available at {best_model_path}")


def main():
    """CLI entry point for training."""
    parser = argparse.ArgumentParser(description="Train RL market making agent")
    parser.add_argument(
        "--config",
        type=str,
        default="configs/ppo_config.yaml",
        help="Path to PPO config YAML file",
    )
    parser.add_argument(
        "--timesteps",
        type=int,
        default=200000,
        help="Total training timesteps",
    )
    parser.add_argument(
        "--output_dir",
        type=str,
        default="models/rl/",
        help="Output directory for models",
    )
    
    args = parser.parse_args()
    
    train_agent(
        config_path=args.config,
        timesteps=args.timesteps,
        output_dir=args.output_dir,
    )


if __name__ == "__main__":
    main()

