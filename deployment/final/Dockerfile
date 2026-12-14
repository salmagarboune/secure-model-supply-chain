# Built FROM the existing runtime, by the release workflow only.
FROM fashion-inference:1.2.0
USER root
COPY cosign kit /usr/local/bin/
COPY verify_modelkit.py release-config.json fetch_verified_model.py /app/modelkit-init/
RUN chmod 0755 /usr/local/bin/cosign /usr/local/bin/kit
RUN chown 10001:10001 /models && chmod 0755 /models
USER 10001:10001
