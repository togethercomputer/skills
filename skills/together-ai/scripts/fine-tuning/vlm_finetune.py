#!/usr/bin/env python3
"""
Together AI Fine-Tuning -- VLM (Vision-Language) Fine-Tuning (SDK 3.x)

Prepare image+text training data with base64-encoded images, upload,
and fine-tune a vision-language model.

The default model also reasons, so add a `reasoning` field to the assistant
messages in your own data. Training without it can degrade the model's reasoning.

Usage:
    python vlm_finetune.py
    python vlm_finetune.py --training-file vlm.jsonl --model Qwen/Qwen3.5-9B
    python vlm_finetune.py --sample-image-url https://example.com/image.jpg

Requires:
    uv pip install --upgrade "together>=3" requests
    export TOGETHER_API_KEY=your_key

Billing note: the deployment bills per minute per running replica until you
tear it down. The script prints the teardown command at the end.
"""

import argparse
import base64
import json
import tempfile
import time
from pathlib import Path

import requests
from together import Together

client = Together()

# SDK 3.x base URLs omit /v1; each method adds its own version.
INFERENCE_BASE_URL = "https://api-inference.together.ai"


def wait_for_file_ready(file_id: str, poll_interval: int = 5) -> None:
    """Block until server-side fine-tuning validation finishes for ``file_id``."""
    while True:
        meta = client.files.retrieve(file_id)
        if meta.processing_status == "COMPLETED":
            return
        if meta.processing_status == "INVALID_FORMAT":
            raise ValueError(
                f"file {file_id} is not suitable for fine-tuning: {meta.validation_report}"
            )
        if meta.processing_status == "FAILED":
            raise RuntimeError(
                f"file {file_id} processing did not complete: {meta.validation_report}"
            )
        time.sleep(poll_interval)


def url_to_base64(url: str, mime_type: str = "image/jpeg") -> str:
    """Download an image URL and return a base64 data URI."""
    response = requests.get(url, timeout=60)
    response.raise_for_status()
    encoded = base64.b64encode(response.content).decode("utf-8")
    return f"data:{mime_type};base64,{encoded}"


def sample_training_data(image_data_uri: str) -> list[dict]:
    """Return a small VLM fine-tuning dataset."""
    return [
        {
            "messages": [
                {
                    "role": "system",
                    "content": [{"type": "text", "text": "You are a helpful vision assistant."}],
                },
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": "How many items are in this image?"},
                        {"type": "image_url", "image_url": {"url": image_data_uri}},
                    ],
                },
                {
                    "role": "assistant",
                    "content": [{"type": "text", "text": "There are 3 items in the image."}],
                },
            ]
        },
        {
            "messages": [
                {
                    "role": "system",
                    "content": [{"type": "text", "text": "You are a helpful vision assistant."}],
                },
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": "Describe what you see in this image."},
                        {"type": "image_url", "image_url": {"url": image_data_uri}},
                    ],
                },
                {
                    "role": "assistant",
                    "content": [
                        {
                            "type": "text",
                            "text": "The image shows a desk with a laptop, a coffee mug, and a notebook.",
                        }
                    ],
                },
            ]
        },
    ]


def create_temp_dataset(rows: list[dict]) -> Path:
    """Write JSONL rows to a temporary file."""
    with tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False, encoding="utf-8") as temp_file:
        for example in rows:
            temp_file.write(json.dumps(example) + "\n")
        return Path(temp_file.name)


def resolve_project_id() -> str:
    """TOGETHER_PROJECT_ID if set, else the project of a project-scoped API key."""
    if client.project_id:
        return client.project_id
    identity = client.whoami()
    project = getattr(identity, "project", None)
    if project is None:
        raise SystemExit(f"whoami returned {identity.type}, which has no project: set TOGETHER_PROJECT_ID.")
    return project.id


def deploy_fine_tuned_model(
    model_object_id: str,
    endpoint_name: str,
    config_id: str | None = None,
    poll_interval: int = 30,
):
    """Serve a completed fine-tune on dedicated model inference and wait for READY.

    The SDK version of ``tg endpoints deploy <model_object_id> --endpoint <name>``:
    pick a config for the base model, create the endpoint, attach a deployment,
    and route all traffic to it. Returns the endpoint and the deployment.
    """
    project_id = resolve_project_id()
    model = client.models.retrieve(model_object_id, project_id=project_id)

    # Configs are published for the base model.
    configs = list(
        client.models.configs.list(
            project_id=project_id,
            reference_model=model.base_model or f"projects/{model.project_id}/models/{model.id}",
        )
    )
    if config_id:
        config = next((c for c in configs if c.id == config_id), None)
        if config is None:
            raise SystemExit(f"Config {config_id} is not valid for {model_object_id}")
    else:
        # Skip configs that serve LoRA adapters on a shared base model.
        candidates = [
            c
            for c in configs
            if not any(s.key == "adapter_mode" and s.value in ("dynamic", "fixed") for s in c.selectors or [])
        ]
        if len(candidates) != 1:
            available = ", ".join(c.id for c in candidates) or "none"
            raise SystemExit(f"Choose a config with --config (available: {available})")
        config = candidates[0]

    endpoint = client.endpoints.create(project_id=project_id, name=endpoint_name)
    print(f"Created endpoint: {endpoint.id} ({endpoint.name})")
    deployment = client.endpoints.deployments.create(
        endpoint.id,
        project_id=project_id,
        name=f"{endpoint_name}-deployment",
        model=f"projects/{model.project_id}/models/{model.id}",
        # Use the config's own project: public configs can belong to another project.
        config=f"projects/{config.project_id}/configs/{config.id}",
        autoscaling={"min_replicas": 1, "max_replicas": 1},
    )
    print(f"Created deployment: {deployment.id}")

    # A READY deployment serves nothing until it is in the endpoint's traffic split.
    client.endpoints.update(
        endpoint.id,
        project_id=project_id,
        traffic_split=[{"deployment_id": deployment.id, "weight": 1}],
    )

    while True:
        current = client.endpoints.deployments.retrieve(
            deployment.id, project_id=project_id, endpoint_id=endpoint.id
        )
        print(f"  Deployment state: {current.status.state}")
        if current.status.state == "DEPLOYMENT_STATE_READY":
            return endpoint, deployment
        if current.status.state == "DEPLOYMENT_STATE_FAILED":
            print(f"Deployment failed: {current.status.message}")
            raise SystemExit(1)
        time.sleep(poll_interval)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Together AI VLM fine-tuning workflow")
    parser.add_argument("--training-file", help="Path to a VLM training JSONL file")
    parser.add_argument("--model", default="Qwen/Qwen3.5-9B", help="Base VLM to fine-tune")
    parser.add_argument("--suffix", default="vlm-v1", help="Suffix for the fine-tuned model")
    parser.add_argument("--n-epochs", type=int, default=3, help="Number of training epochs")
    parser.add_argument("--learning-rate", type=float, default=1e-5, help="Training learning rate")
    parser.add_argument(
        "--train-vision",
        action="store_true",
        help="Also train the vision encoder instead of text-only LoRA updates",
    )
    parser.add_argument("--poll-interval", type=int, default=30, help="Seconds between status checks")
    parser.add_argument("--sample-image-url", help="Optional image URL to embed into the bundled sample dataset")
    parser.add_argument(
        "--test-prompt",
        default="What do you see in this image?",
        help="Prompt to use when testing the fine-tuned model",
    )
    parser.add_argument(
        "--endpoint-name",
        default="vlm-finetuned",
        help="Name for the new dedicated endpoint (unique in your project)",
    )
    parser.add_argument(
        "--config",
        default=None,
        help="Config ID (cr_...) when the base model has more than one; list with tg models configs",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    data_path: Path | None = None
    upload_path = args.training_file
    sample_image = (
        url_to_base64(args.sample_image_url)
        if args.sample_image_url
        else "data:image/jpeg;base64,/9j/4AAQSkZJRg=="
    )
    if upload_path is None:
        vlm_training_data = sample_training_data(sample_image)
        data_path = create_temp_dataset(vlm_training_data)
        upload_path = str(data_path)
        print(f"Wrote {len(vlm_training_data)} VLM examples to {data_path}")

    # --- 2. Upload ---
    try:
        file_resp = client.files.upload(file=upload_path, purpose="fine-tune", check=True)
    finally:
        if data_path is not None:
            data_path.unlink(missing_ok=True)
    print(f"Uploaded file: {file_resp.id}")

    # Wait for server-side validation before starting training.
    print("Waiting for server-side validation...")
    wait_for_file_ready(file_resp.id)
    print("File ready for fine-tuning.")

    # --- 3. Start VLM LoRA fine-tuning ---
    job = client.fine_tuning.create(
        training_file=file_resp.id,
        model=args.model,
        lora=True,
        train_vision=args.train_vision,
        n_epochs=args.n_epochs,
        learning_rate=args.learning_rate,
        suffix=args.suffix,
    )
    print(f"Created VLM fine-tuning job: {job.id}")

    # --- 4. Monitor ---
    while True:
        status = client.fine_tuning.retrieve(id=job.id)
        print(f"  Status: {status.status}")
        if status.status == "completed":
            print(f"\nVLM training complete! Output: {status.x_model_output_name}")
            break
        if status.status in ("failed", "cancelled"):
            print(f"Job ended: {status.status}")
            raise SystemExit(1)
        time.sleep(args.poll_interval)

    # --- 5. Deploy and test VLM inference ---
    print("\n--- Deploying fine-tuned VLM ---")
    # Deploy by the registry ID (ml_...). model_output_name is not deployable.
    if not status.api_model_object_id:
        print("No model_object_id on the job: its weights did not reach the model registry.")
        raise SystemExit(1)
    endpoint, deployment = deploy_fine_tuned_model(
        status.api_model_object_id, args.endpoint_name, args.config, args.poll_interval
    )

    print("\n--- Testing VLM inference ---")
    # Inference takes the endpoint string (endpoint.name) on the inference base URL.
    inference_client = Together(base_url=INFERENCE_BASE_URL)
    response = inference_client.chat.completions.create(
        model=endpoint.name,
        messages=[
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": args.test_prompt},
                    {"type": "image_url", "image_url": {"url": sample_image}},
                ],
            }
        ],
        max_tokens=4096,  # leaves room for a reasoning trace before the answer
    )
    print(f"VLM response: {response.choices[0].message.content}")
    print(f"\nDeployment {deployment.id} is running and bills per minute. Tear it down when done:")
    print(f"  tg endpoints rm {endpoint.id} --force")


if __name__ == "__main__":
    main()
