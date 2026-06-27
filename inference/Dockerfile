# vLLM OpenAI-compatible server for RunPod. The model is pulled from Hugging Face at
# startup (set HF_TOKEN if the weights are gated). Tune flags via env (see start.sh).
FROM vllm/vllm-openai:latest

COPY start.sh /start.sh
RUN chmod +x /start.sh

EXPOSE 8000

ENTRYPOINT ["/start.sh"]
