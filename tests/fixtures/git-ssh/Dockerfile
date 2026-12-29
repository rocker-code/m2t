ARG BASE_IMAGE=m2t-runner:dev
FROM ${BASE_IMAGE}
USER root
RUN apt-get update \
    && apt-get install -y --no-install-recommends openssh-server \
    && rm -rf /var/lib/apt/lists/* \
    && rm -f /etc/ssh/ssh_host_* \
    && mkdir -p /run/sshd
USER m2t
WORKDIR /home/m2t
HEALTHCHECK --interval=2s --timeout=3s CMD ssh-keyscan -T 2 -p 2222 -t ed25519 127.0.0.1
