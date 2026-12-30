#!/usr/bin/env python3
"""
Together AI Fine-Tuning -- Function Calling Fine-Tuning (SDK 3.x)

Prepare function calling training data, upload, fine-tune, and test.

The sample data has a parallel tool call, which some models reject (Llama 3.1 8B,
Llama 3.3 70B, and gpt-oss). The default model also reasons, so add a `reasoning`
field to the assistant messages in your own data. Training without it can degrade
the model's reasoning.

Usage:
    python function_calling_finetune.py
    python function_calling_finetune.py --training-file tools.jsonl --model Qwen/Qwen3.5-9B
    python function_calling_finetune.py --suffix fc-bot-v2

Requires:
    uv pip install --upgrade "together>=3"
    export TOGETHER_API_KEY=your_key

Billing note: the deployment bills per minute per running replica until you
tear it down. The script prints the teardown command at the end.
"""

import argparse
import json
import tempfile
import time
from pathlib import Path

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


def build_tools() -> list[dict]:
    """Return sample tool definitions used by the demo dataset and test prompt."""
    return [
        {
            "type": "function",
            "function": {
                "name": "get_weather",
                "description": "Get the current weather in a city",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "city": {
                            "type": "string",
                            "description": "The city name, e.g. San Francisco",
                        },
                        "unit": {
                            "type": "string",
                            "enum": ["celsius", "fahrenheit"],
                        },
                    },
                    "required": ["city"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "search_restaurants",
                "description": "Search for restaurants in a city",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "city": {"type": "string", "description": "City name"},
                        "cuisine": {"type": "string", "description": "Cuisine type"},
                    },
                    "required": ["city"],
                },
            },
        },
    ]


def sample_training_data(tools: list[dict]) -> list[dict]:
    """Return a small function-calling fine-tuning dataset."""
    return [
        {
            "tools": tools,
            "messages": [
                {"role": "user", "content": "What's the weather like in San Francisco?"},
                {
                    "role": "assistant",
                    "tool_calls": [
                        {
                            "id": "call_1",
                            "type": "function",
                            "function": {
                                "name": "get_weather",
                                "arguments": '{"city": "San Francisco", "unit": "fahrenheit"}',
                            },
                        }
                    ],
                },
                {
                    "role": "tool",
                    "tool_call_id": "call_1",
                    "content": '{"temp": 65, "condition": "foggy", "unit": "fahrenheit"}',
                },
                {
                    "role": "assistant",
                    "content": "It's currently 65F and foggy in San Francisco.",
                },
            ],
        },
        {
            "tools": tools,
            "messages": [
                {"role": "user", "content": "Find me Italian restaurants in NYC"},
                {
                    "role": "assistant",
                    "tool_calls": [
                        {
                            "id": "call_2",
                            "type": "function",
                            "function": {
                                "name": "search_restaurants",
                                "arguments": '{"city": "New York", "cuisine": "Italian"}',
                            },
                        }
                    ],
                },
                {
                    "role": "tool",
                    "tool_call_id": "call_2",
                    "content": '{"restaurants": ["Carbone", "L\'Artusi", "Via Carota"]}',
                },
                {
                    "role": "assistant",
                    "content": (
                        "Here are some top Italian restaurants in NYC: "
                        "Carbone, L'Artusi, and Via Carota."
                    ),
                },
            ],
        },
        {
            "tools": tools,
            "messages": [
                {
                    "role": "user",
                    "content": "What's the weather in Chicago and find me restaurants there?",
                },
                {
                    "role": "assistant",
                    "tool_calls": [
                        {
                            "id": "call_3",
                            "type": "function",
                            "function": {
                                "name": "get_weather",
                                "arguments": '{"city": "Chicago", "unit": "fahrenheit"}',
                            },
                        },
                        {
                            "id": "call_4",
                            "type": "function",
                            "function": {
                                "name": "search_restaurants",
                                "arguments": '{"city": "Chicago"}',
                            },
                        },
                    ],
                },
                {
                    "role": "tool",
                    "tool_call_id": "call_3",
                    "content": '{"temp": 45, "condition": "windy", "unit": "fahrenheit"}',
                },
                {
                    "role": "tool",
                    "tool_call_id": "call_4",
                    "content": '{"restaurants": ["Alinea", "Girl & The Goat", "Au Cheval"]}',
                },
                {
                    "role": "assistant",
                    "content": (
                        "Chicago is currently 45F and windy. For dining, I recommend "
                        "Alinea, Girl & The Goat, or Au Cheval."
                    ),
                },
            ],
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
    parser = argparse.ArgumentParser(description="Together AI function-calling fine-tuning workflow")
    parser.add_argument("--training-file", help="Path to a training JSONL file")
    parser.add_argument("--model", default="Qwen/Qwen3.5-9B", help="Base model to fine-tune")
    parser.add_argument("--suffix", default="fc-bot-v1", help="Suffix for the fine-tuned model")
    parser.add_argument("--n-epochs", type=int, default=3, help="Number of training epochs")
    parser.add_argument("--learning-rate", type=float, default=1e-5, help="Training learning rate")
    parser.add_argument("--poll-interval", type=int, default=30, help="Seconds between status checks")
    parser.add_argument(
        "--test-prompt",
        default="What's the weather in Boston?",
        help="Prompt to use when probing the fine-tuned model",
    )
    parser.add_argument(
        "--endpoint-name",
        default="fc-finetuned",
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
    tools = build_tools()
    data_path: Path | None = None
    upload_path = args.training_file
    if upload_path is None:
        training_data = sample_training_data(tools)
        data_path = create_temp_dataset(training_data)
        upload_path = str(data_path)
        print(f"Wrote {len(training_data)} function calling examples to {data_path}")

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

    # --- 3. Start LoRA fine-tuning ---
    job = client.fine_tuning.create(
        training_file=file_resp.id,
        model=args.model,
        lora=True,
        n_epochs=args.n_epochs,
        learning_rate=args.learning_rate,
        suffix=args.suffix,
    )
    print(f"Created job: {job.id}")

    # --- 4. Monitor ---
    while True:
        status = client.fine_tuning.retrieve(id=job.id)
        print(f"  Status: {status.status}")
        if status.status == "completed":
            print(f"\nTraining complete! Output: {status.x_model_output_name}")
            break
        if status.status in ("failed", "cancelled"):
            print(f"Job ended: {status.status}")
            raise SystemExit(1)
        time.sleep(args.poll_interval)

    # --- 5. Deploy and test function calling with fine-tuned model ---
    print("\n--- Deploying fine-tuned model ---")
    # Deploy by the registry ID (ml_...). model_output_name is not deployable.
    if not status.api_model_object_id:
        print("No model_object_id on the job: its weights did not reach the model registry.")
        raise SystemExit(1)
    endpoint, deployment = deploy_fine_tuned_model(
        status.api_model_object_id, args.endpoint_name, args.config, args.poll_interval
    )

    print("\n--- Testing function calling ---")
    # Inference takes the endpoint string (endpoint.name) on the inference base URL.
    inference_client = Together(base_url=INFERENCE_BASE_URL)
    response = inference_client.chat.completions.create(
        model=endpoint.name,
        messages=[{"role": "user", "content": args.test_prompt}],
        tools=tools,
    )

    tool_calls = response.choices[0].message.tool_calls
    if tool_calls:
        for tool_call in tool_calls:
            print(f"  Tool call: {tool_call.function.name}({tool_call.function.arguments})")
    else:
        print(f"  Response: {response.choices[0].message.content}")
    print(f"\nDeployment {deployment.id} is running and bills per minute. Tear it down when done:")
    print(f"  tg endpoints rm {endpoint.id} --force")


if __name__ == "__main__":
    main()
