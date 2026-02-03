#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = [
#     "litellm"
# ]
# ///

import litellm

def check_web_search(model_name):
    """Check if a model supports web search"""
    try:
        return litellm.supports_web_search(model=model_name)
    except Exception:
        return False

def show_models():
    """Show available models by provider with web search support"""
    
    print("=== OpenAI Models ===")
    print(f"{'Model':<40} {'Web Search'}")
    print("-" * 52)
    openai_models = [
        "gpt-4o",
        "gpt-4o-mini", 
        "gpt-4o-search-preview",
        "gpt-3.5-turbo",
        "o1-preview",
        "o1-mini"
    ]
    for model in openai_models:
        full_model = f"openai/{model}"
        web_search = "✓" if check_web_search(full_model) else "✗"
        print(f"{full_model:<40} {web_search}")
    
    print("\n=== Anthropic Models ===")
    print(f"{'Model':<40} {'Web Search'}")
    print("-" * 52)
    anthropic_models = [
        "claude-3-haiku-20240307",
        "claude-3-sonnet-20240229", 
        "claude-3-opus-20240229",
        "claude-3-5-sonnet-20240620",
        "claude-3-5-sonnet-20241022",
        "claude-sonnet-4-20250514"
    ]
    for model in anthropic_models:
        full_model = f"anthropic/{model}"
        web_search = "✓" if check_web_search(full_model) else "✗"
        print(f"{full_model:<40} {web_search}")
    
    print("\n=== Google/Vertex AI Models ===")
    print(f"{'Model':<40} {'Web Search'}")
    print("-" * 52)
    google_models = [
        "gemini-1.5-pro",
        "gemini-1.5-flash",
        "gemini-pro",
        "gemini-pro-vision"
    ]
    for model in google_models:
        full_model = f"vertex_ai/{model}"
        web_search = "✓" if check_web_search(full_model) else "✗"
        print(f"{full_model:<40} {web_search}")
    
    print("\n=== xAI Models ===")
    print(f"{'Model':<40} {'Web Search'}")
    print("-" * 52)
    xai_models = [
        "grok-2-latest",
        "grok-beta",
        "grok-vision-beta"
    ]
    for model in xai_models:
        full_model = f"xai/{model}"
        web_search = "✓" if check_web_search(full_model) else "✗"
        print(f"{full_model:<40} {web_search}")

    print("\n=== Perplexity Models (Web Search) ===")
    print(f"{'Model':<40} {'Web Search'}")
    print("-" * 52)
    perplexity_models = [
        "perplexity/llama-3.1-sonar-large-128k-online",
        "perplexity/llama-3.1-sonar-small-128k-online"
    ]
    for model in perplexity_models:
        web_search = "✓" if check_web_search(model) else "✗"
        print(f"{model:<40} {web_search}")

if __name__ == "__main__":
    show_models()
