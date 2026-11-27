# Production-grade Dockerfile for Wisecow Application
FROM debian:bookworm-slim

ENV DEBIAN_FRONTEND=noninteractive

# Install fortune-mod, cowsay, netcat-openbsd, and curl for healthcheck
RUN apt-get update && \
    apt-get install -y --no-install-recommends \
        fortune-mod \
        cowsay \
        netcat-openbsd \
        curl && \
    apt-get clean && \
    rm -rf /var/lib/apt/lists/*

# fortune and cowsay binaries are installed in /usr/games on Debian/Ubuntu
ENV PATH="/usr/games:${PATH}"

# Create a non-root user and group for running the application
RUN groupadd -r wisecow && \
    useradd -r -g wisecow -d /app -s /sbin/nologin wisecow

WORKDIR /app

# Copy application script and set permissions
COPY --chown=wisecow:wisecow wisecow.sh ./wisecow.sh
RUN chmod +x ./wisecow.sh

USER wisecow

EXPOSE 4499

HEALTHCHECK --interval=30s --timeout=5s --start-period=5s --retries=3 \
    CMD curl -fsS http://127.0.0.1:4499 > /dev/null || exit 1

CMD ["./wisecow.sh"]
