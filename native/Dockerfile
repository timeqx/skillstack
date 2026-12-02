FROM docker.io/library/ubuntu:24.04
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates curl libgomp1 libcurl4t64 nodejs npm python3 git ripgrep && rm -rf /var/lib/apt/lists/*
RUN curl -fsSL https://github.com/ggml-org/llama.cpp/releases/download/b8407/llama-b8407-bin-ubuntu-x64.tar.gz -o /tmp/llama.tgz && echo '89445944f588b8d92902d4af2e853e975bbde899954d42824960edd7ac228555  /tmp/llama.tgz' | sha256sum -c - && mkdir /opt/llama && tar xzf /tmp/llama.tgz --strip-components=1 -C /opt/llama && rm /tmp/llama.tgz
RUN npm install -g @openai/codex@0.167.0 @anthropic-ai/claude-code@2.1.161 && npm cache clean --force && codex --version && claude --version && /opt/llama/llama-server --version
ENV HOME=/home/bench LD_LIBRARY_PATH=/opt/llama
COPY session.py /opt/skillstack/session.py
USER 65534:65534
WORKDIR /tmp
ENTRYPOINT ["python3","-I","/opt/skillstack/session.py"]
