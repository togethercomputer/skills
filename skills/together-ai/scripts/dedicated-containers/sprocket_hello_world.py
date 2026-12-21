#!/usr/bin/env python3
"""
Together AI Dedicated Containers — Sprocket Hello World App

A minimal Sprocket worker template. Deploy with `tg beta jig deploy`.

This file is the application entrypoint (app.py). Pair it with a
pyproject.toml configuration (see example below).

Usage:
    # Local test (requires sprocket installed)
    python sprocket_hello_world.py

    # Deploy to Together
    tg beta jig deploy

Requires:
    uv add "sprocket>=0.1.8" --index https://pypi.together.ai/
    # For deployment: uv tool install "together[cli]>=3.1.0"

Example pyproject.toml:
    [project]
    name = "my-sprocket-app"
    version = "0.1.0"
    dependencies = ["sprocket>=0.1.8"]

    [[tool.uv.index]]
    name = "together-pypi"
    url = "https://pypi.together.ai/"

    [tool.uv.sources]
    sprocket = { index = "together-pypi" }

    [tool.jig]
    name = "my-hello-world"

    [tool.jig.image]
    python_version = "3.11"
    cmd = "python app.py --queue"
    copy = ["app.py"]

    [tool.jig.deploy]
    gpu_type = "none"
    gpu_count = 0
    cpu = 1
    memory = 2
    storage = 10
    min_replicas = 1
    max_replicas = 1
    port = 8000
    health_check_path = "/health"
"""

import sprocket


class HelloModel(sprocket.Sprocket):
    """Minimal Sprocket worker — return a greeting."""

    def setup(self) -> None:
        """Called once at startup. Load models, weights, or resources here."""
        self.greeting = "Hello"
        print("Model loaded and ready.")

    def predict(self, args: dict) -> dict:
        """Called for each job. Process input and return output.

        Args:
            args: Job payload dict (from queue submission or HTTP request).

        Returns:
            dict: Response payload sent back to the caller.
        """
        name = args.get("name", "world")
        return {"message": f"{self.greeting}, {name}!"}

    def shutdown(self) -> None:
        """Called on graceful shutdown. Optional cleanup."""
        print("Shutting down.")


if __name__ == "__main__":
    sprocket.run(HelloModel())
