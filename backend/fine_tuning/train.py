"""
QLoRA Fine-Tuning Module for Proposal Generation.

Fine-tunes a base LLM (Mistral-7B or Llama-3-8B) using:
- BitsAndBytes 4-bit quantization
- PEFT LoRA adapters
- HuggingFace Trainer

Dataset format: JSONL with {"instruction": "...", "input": "...", "output": "..."}

Usage:
    python backend/fine_tuning/train.py --base-model mistralai/Mistral-7B-v0.1 --data ./fine_tuning/data/proposals.jsonl --output ./fine_tuning/adapters/proposal-lora

Hardware: Requires CUDA GPU with >= 16GB VRAM for 4-bit quantization.
"""

import os
import json
import argparse
from pathlib import Path
from typing import Optional
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Imports are conditional to avoid breaking the backend if GPU/packages are unavailable
try:
    import torch
    from transformers import (
        AutoModelForCausalLM,
        AutoTokenizer,
        BitsAndBytesConfig,
        TrainingArguments,
        Trainer,
        DataCollatorForSeq2Seq,
    )
    from peft import (
        LoraConfig,
        get_peft_model,
        TaskType,
        PeftModel,
        prepare_model_for_kbit_training,
    )
    from datasets import Dataset
    import bitsandbytes as bnb
    TRAINING_AVAILABLE = True
except ImportError:
    TRAINING_AVAILABLE = False
    logger.warning("Training dependencies not installed. Install: pip install transformers peft bitsandbytes datasets accelerate")


# ─────────────────────────────────────────────
# Sample Training Data Generator
# ─────────────────────────────────────────────

SAMPLE_TRAINING_DATA = [
    {
        "instruction": "Generate a professional executive summary for the following project proposal.",
        "input": "Project: E-Commerce Platform Rebuild. Client: RetailCorp. Budget: $150,000. Timeline: 26 weeks. Team: 8 engineers. Technologies: React, Node.js, PostgreSQL.",
        "output": "RetailCorp's digital transformation begins here. We propose a comprehensive rebuild of your e-commerce platform leveraging modern microservices architecture with React on the frontend and Node.js-powered APIs on the backend. Our 8-person team will deliver a scalable, high-performance solution over 26 weeks, with a total investment of $150,000. By the end of engagement, RetailCorp will operate a platform capable of handling 10x current transaction volumes with 99.9% uptime SLA.",
    },
    {
        "instruction": "Generate a milestone plan for this software project.",
        "input": "Project: Healthcare Analytics Dashboard. Timeline: 20 weeks. Team: 6 engineers. Phases needed: 4.",
        "output": "Phase 1 - Discovery & Design (Weeks 1-4): Stakeholder interviews, requirements documentation, system architecture design, database schema design. Phase 2 - Core Development (Weeks 5-12): Backend API development, data pipeline implementation, authentication system, core dashboard components. Phase 3 - Integration & QA (Weeks 13-17): Third-party integrations, end-to-end testing, performance testing, security audit. Phase 4 - UAT & Deployment (Weeks 18-20): User acceptance testing, production deployment, team training, handover documentation.",
    },
    {
        "instruction": "Write a risk management section for a project proposal.",
        "input": "Project has: legacy system integration, fixed price contract, healthcare regulatory requirements, team of 5 over 24 weeks, $180,000 budget.",
        "output": "Risk Management Strategy: We have identified three primary risk vectors for this engagement. First, legacy system integration complexity will be mitigated by dedicating the first sprint entirely to integration discovery and API assessment before committing to implementation approach. Second, the fixed-price commercial structure is protected by a formal change request process requiring executive sign-off for any scope modifications. Third, healthcare regulatory compliance (HIPAA) will be addressed by engaging our certified compliance consultant from day one, with regulatory checkpoints built into every phase gate review.",
    },
    {
        "instruction": "Describe the team structure for a consulting project.",
        "input": "Project needs: backend API development, frontend UI, DevOps, QA. Team size: 6. Duration: 18 weeks.",
        "output": "Team Composition: The engagement will be staffed with six dedicated professionals. The Project Manager (1 FTE) will own stakeholder communication, risk management, and sprint ceremonies. The Technical Lead / Senior Backend Engineer (1 FTE) will architect the system and lead API development. Two Mid-Level Full-Stack Engineers (2 FTE) will implement frontend and backend features in parallel. The QA Engineer (1 FTE) will own test strategy, automation, and sign-off processes. The DevOps Engineer (0.5 FTE, shared) will configure CI/CD pipelines, infrastructure, and monitoring from day one.",
    },
    {
        "instruction": "Write an investment summary for a consulting proposal.",
        "input": "Total budget: $120,000. Payment structure: 4 milestones. Project: SaaS Platform Build. Timeline: 22 weeks.",
        "output": "Investment Summary: The total investment for the SaaS Platform Build engagement is $120,000, structured across four milestone payment gates to align cost with delivered value. Gate 1 (Discovery Complete): $24,000 (20%). Gate 2 (MVP Development Complete): $42,000 (35%). Gate 3 (Integration & QA Complete): $30,000 (25%). Gate 4 (Production Launch): $24,000 (20%). This structure ensures client confidence at each stage while providing our team the financial certainty to allocate resources effectively throughout the engagement.",
    },
]


def generate_sample_dataset(output_path: str = "./fine_tuning/data/proposals.jsonl", n_samples: int = 100):
    """
    Generate a synthetic training dataset by augmenting sample examples.
    In production, replace with real proposal data.
    """
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)

    import random
    budgets = [50000, 75000, 90000, 120000, 150000, 175000, 200000, 250000]
    timelines = [8, 12, 16, 20, 24, 28, 32]
    teams = [3, 4, 5, 6, 7, 8, 10]
    industries = ["Retail", "Healthcare", "Finance", "Education", "Technology", "Manufacturing"]
    project_types = ["Platform Build", "Migration", "Analytics Dashboard", "API Integration", "Mobile App"]

    samples = list(SAMPLE_TRAINING_DATA)

    # Generate augmented samples
    for _ in range(n_samples - len(SAMPLE_TRAINING_DATA)):
        budget = random.choice(budgets)
        timeline = random.choice(timelines)
        team = random.choice(teams)
        industry = random.choice(industries)
        project_type = random.choice(project_types)

        sample = random.choice(SAMPLE_TRAINING_DATA).copy()
        sample["input"] = sample["input"].replace("$150,000", f"${budget:,}")
        sample["input"] = sample["input"].replace("26 weeks", f"{timeline} weeks")
        sample["input"] = sample["input"].replace("8 engineers", f"{team} engineers")
        samples.append(sample)

    with open(output_path, "w") as f:
        for sample in samples:
            f.write(json.dumps(sample) + "\n")

    logger.info(f"Generated {len(samples)} training samples at {output_path}")
    return output_path


# ─────────────────────────────────────────────
# QLoRA Training
# ─────────────────────────────────────────────

def format_prompt(example: dict) -> str:
    """Format training example into Alpaca-style prompt."""
    return f"""### Instruction:
{example['instruction']}

### Input:
{example['input']}

### Response:
{example['output']}"""


def load_training_data(jsonl_path: str) -> Dataset:
    """Load JSONL training data into HuggingFace Dataset."""
    data = []
    with open(jsonl_path, "r") as f:
        for line in f:
            data.append(json.loads(line.strip()))
    return Dataset.from_list(data)


def train_qlora(
    base_model: str = "mistralai/Mistral-7B-v0.1",
    data_path: str = "./fine_tuning/data/proposals.jsonl",
    output_dir: str = "./fine_tuning/adapters/proposal-lora",
    num_epochs: int = 3,
    batch_size: int = 4,
    learning_rate: float = 2e-4,
    max_seq_length: int = 1024,
    lora_r: int = 16,
    lora_alpha: int = 32,
    lora_dropout: float = 0.05,
):
    """
    Fine-tune a causal LLM using QLoRA (4-bit quantized LoRA).
    
    Args:
        base_model: HuggingFace model ID or local path
        data_path: Path to JSONL training data
        output_dir: Where to save LoRA adapter weights
        num_epochs: Training epochs
        batch_size: Gradient accumulation batch size
        learning_rate: AdamW learning rate
        max_seq_length: Max token length per sample
        lora_r: LoRA rank
        lora_alpha: LoRA alpha scaling factor
        lora_dropout: LoRA dropout rate
    """
    if not TRAINING_AVAILABLE:
        raise RuntimeError("Training dependencies not installed. Run: pip install transformers peft bitsandbytes datasets accelerate")

    if not torch.cuda.is_available():
        logger.warning("CUDA not available. Training will be very slow on CPU. Consider using a GPU instance.")

    logger.info(f"Loading base model: {base_model}")

    # 4-bit quantization config
    bnb_config = BitsAndBytesConfig(
        load_in_4bit=True,
        bnb_4bit_quant_type="nf4",
        bnb_4bit_compute_dtype=torch.bfloat16,
        bnb_4bit_use_double_quant=True,
    )

    # Load base model
    model = AutoModelForCausalLM.from_pretrained(
        base_model,
        quantization_config=bnb_config,
        device_map="auto",
        trust_remote_code=True,
    )
    model.config.use_cache = False
    model.config.pretraining_tp = 1

    # Load tokenizer
    tokenizer = AutoTokenizer.from_pretrained(base_model, trust_remote_code=True)
    tokenizer.pad_token = tokenizer.eos_token
    tokenizer.padding_side = "right"

    # Prepare model for k-bit training
    model = prepare_model_for_kbit_training(model)

    # LoRA configuration
    lora_config = LoraConfig(
        r=lora_r,
        lora_alpha=lora_alpha,
        target_modules=["q_proj", "v_proj", "k_proj", "o_proj", "gate_proj", "up_proj", "down_proj"],
        lora_dropout=lora_dropout,
        bias="none",
        task_type=TaskType.CAUSAL_LM,
    )

    # Apply LoRA
    model = get_peft_model(model, lora_config)
    model.print_trainable_parameters()

    # Load and preprocess dataset
    dataset = load_training_data(data_path)

    def tokenize(example):
        text = format_prompt(example)
        tokenized = tokenizer(
            text,
            truncation=True,
            max_length=max_seq_length,
            padding="max_length",
        )
        tokenized["labels"] = tokenized["input_ids"].copy()
        return tokenized

    tokenized_dataset = dataset.map(tokenize, remove_columns=dataset.column_names)

    # Training arguments
    training_args = TrainingArguments(
        output_dir=output_dir,
        num_train_epochs=num_epochs,
        per_device_train_batch_size=batch_size,
        gradient_accumulation_steps=4,
        gradient_checkpointing=True,
        optim="paged_adamw_32bit",
        save_steps=50,
        logging_steps=10,
        learning_rate=learning_rate,
        weight_decay=0.001,
        fp16=False,
        bf16=True,
        max_grad_norm=0.3,
        max_steps=-1,
        warmup_ratio=0.03,
        group_by_length=True,
        lr_scheduler_type="cosine",
        report_to="none",
    )

    # Initialize Trainer
    trainer = Trainer(
        model=model,
        train_dataset=tokenized_dataset,
        args=training_args,
        data_collator=DataCollatorForSeq2Seq(
            tokenizer, model=model, label_pad_token_id=-100, pad_to_multiple_of=8
        ),
    )

    logger.info("Starting QLoRA fine-tuning...")
    trainer.train()

    # Save adapter weights
    Path(output_dir).mkdir(parents=True, exist_ok=True)
    model.save_pretrained(output_dir)
    tokenizer.save_pretrained(output_dir)
    logger.info(f"LoRA adapter saved to {output_dir}")


# ─────────────────────────────────────────────
# Inference with Fine-tuned Model
# ─────────────────────────────────────────────

def load_finetuned_model(base_model: str, adapter_path: str):
    """Load the fine-tuned model with LoRA adapter merged."""
    if not TRAINING_AVAILABLE:
        raise RuntimeError("Inference dependencies not installed.")

    bnb_config = BitsAndBytesConfig(
        load_in_4bit=True,
        bnb_4bit_quant_type="nf4",
        bnb_4bit_compute_dtype=torch.bfloat16,
        bnb_4bit_use_double_quant=True,
    )

    base = AutoModelForCausalLM.from_pretrained(
        base_model,
        quantization_config=bnb_config,
        device_map="auto",
        trust_remote_code=True,
    )

    model = PeftModel.from_pretrained(base, adapter_path)
    tokenizer = AutoTokenizer.from_pretrained(adapter_path)
    logger.info(f"Loaded fine-tuned model from adapter: {adapter_path}")
    return model, tokenizer


def finetuned_inference(model, tokenizer, instruction: str, input_text: str, max_new_tokens: int = 512) -> str:
    """Run inference using the fine-tuned model."""
    prompt = format_prompt({"instruction": instruction, "input": input_text, "output": ""})
    prompt = prompt.rstrip()  # Remove the empty output section

    inputs = tokenizer(prompt, return_tensors="pt").to(model.device)

    with torch.no_grad():
        outputs = model.generate(
            **inputs,
            max_new_tokens=max_new_tokens,
            temperature=0.3,
            do_sample=True,
            top_p=0.9,
            repetition_penalty=1.1,
        )

    generated = tokenizer.decode(outputs[0], skip_special_tokens=True)
    # Extract only the response part
    if "### Response:" in generated:
        generated = generated.split("### Response:")[-1].strip()

    return generated


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="QLoRA Fine-Tuning Script")
    parser.add_argument("--generate-data", action="store_true", help="Generate sample training data")
    parser.add_argument("--train", action="store_true", help="Run fine-tuning")
    parser.add_argument("--inference", action="store_true", help="Test fine-tuned model")
    parser.add_argument("--base-model", default="mistralai/Mistral-7B-v0.1")
    parser.add_argument("--data", default="./fine_tuning/data/proposals.jsonl")
    parser.add_argument("--output", default="./fine_tuning/adapters/proposal-lora")
    parser.add_argument("--epochs", type=int, default=3)
    args = parser.parse_args()

    if args.generate_data:
        generate_sample_dataset(args.data)

    if args.train:
        train_qlora(
            base_model=args.base_model,
            data_path=args.data,
            output_dir=args.output,
            num_epochs=args.epochs,
        )

    if args.inference:
        model, tokenizer = load_finetuned_model(args.base_model, args.output)
        result = finetuned_inference(
            model, tokenizer,
            instruction="Generate a professional executive summary for the following project proposal.",
            input_text="Project: CRM Integration. Client: SalesCo. Budget: $80,000. Timeline: 16 weeks.",
        )
        print("\n=== Fine-tuned Model Output ===")
        print(result)
