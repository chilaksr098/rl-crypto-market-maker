"""RL agent wrapper for Stable-Baselines3 PPO."""

from typing import Optional, Any
from pathlib import Path
import gymnasium as gym
from stable_baselines3 import PPO
from stable_baselines3.common.vec_env import DummyVecEnv, VecNormalize
from stable_baselines3.common.callbacks import CheckpointCallback, EvalCallback
from src.env.live_env import LiveMMEnv
from src.utils.logger import get_logger

logger = get_logger(__name__)


class RLAgent:
    """
    Wrapper for Stable-Baselines3 PPO agent.
    
    Handles model loading, saving, and environment setup.
    """
    
    def __init__(
        self,
        env: Optional[LiveMMEnv] = None,
        model_path: Optional[str] = None,
        policy_kwargs: Optional[dict] = None,
    ):
        """
        Initialize RL agent.
        
        Args:
            env: Gymnasium environment (optional if loading from file)
            model_path: Path to saved model (optional)
            policy_kwargs: Custom policy network kwargs
        """
        self.env = env
        self.model: Optional[PPO] = None
        self.vec_env: Optional[VecNormalize] = None
        
        if model_path:
            self.load(model_path)
        elif env:
            # Create vectorized environment with normalization
            vec_env = DummyVecEnv([lambda: env])
            self.vec_env = VecNormalize(vec_env, norm_obs=True, norm_reward=False)
            
            # Initialize model with default hyperparameters
            self.model = PPO(
                "MlpPolicy",
                self.vec_env,
                policy_kwargs=policy_kwargs or {},
                verbose=1,
            )
        else:
            raise ValueError("Either env or model_path must be provided")
    
    def train(
        self,
        total_timesteps: int,
        callback: Optional[Any] = None,
    ) -> None:
        """
        Train the agent.
        
        Args:
            total_timesteps: Total training timesteps
            callback: Optional callback for training
        """
        if self.model is None:
            raise ValueError("Model not initialized")
        
        logger.info(f"Starting training for {total_timesteps} timesteps")
        self.model.learn(
            total_timesteps=total_timesteps,
            callback=callback,
        )
        logger.info("Training completed")
    
    def predict(self, observation: Optional[Any] = None, deterministic: bool = True) -> tuple:
        """
        Predict action from observation.
        
        Args:
            observation: Optional observation (uses current env state if None)
            deterministic: If True, use deterministic policy
        
        Returns:
            Action and optional state
        """
        if self.model is None:
            raise ValueError("Model not initialized")
        
        if observation is not None:
            # Single observation
            action, state = self.model.predict(observation, deterministic=deterministic)
        elif self.env is not None:
            # Use current env state
            obs, _ = self.env.reset() if not hasattr(self.env, 'current_obs') else (self.env.current_obs, {})
            action, state = self.model.predict(obs, deterministic=deterministic)
        else:
            raise ValueError("No observation or environment provided")
        
        return action, state
    
    def save(self, path: str) -> None:
        """
        Save model and normalization stats.
        
        Args:
            path: Directory path to save model
        """
        if self.model is None:
            raise ValueError("Model not initialized")
        
        path_obj = Path(path)
        path_obj.mkdir(parents=True, exist_ok=True)
        
        # Save model
        model_file = path_obj / "model.zip"
        self.model.save(str(model_file))
        
        # Save normalization stats if available
        if self.vec_env is not None:
            vec_norm_file = path_obj / "vec_normalize.pkl"
            self.vec_env.save(str(vec_norm_file))
        
        logger.info(f"Model saved to {path}")
    
    def load(self, path: str) -> None:
        """
        Load model and normalization stats.
        
        Args:
            path: Path to model file or directory
        """
        path_obj = Path(path)
        
        if path_obj.is_dir():
            model_file = path_obj / "model.zip"
            vec_norm_file = path_obj / "vec_normalize.pkl"
        else:
            model_file = path_obj
            vec_norm_file = path_obj.parent / "vec_normalize.pkl"
        
        if not model_file.exists():
            raise FileNotFoundError(f"Model file not found: {model_file}")
        
        # Load model
        self.model = PPO.load(str(model_file))
        
        # Load normalization stats if available
        if vec_norm_file.exists():
            self.vec_env = VecNormalize.load(str(vec_norm_file), self.model.get_env())
            logger.info(f"Loaded normalization stats from {vec_norm_file}")
        
        logger.info(f"Model loaded from {model_file}")

