FROM postgres@sha256:84962f84a57fd2e6333de040999ad81cb6497e10bbf428579955fec06c5db325
# Run the entrypoint as postgres from the start. No root privilege switch needed.
RUN apk upgrade --no-cache && rm /usr/local/bin/gosu
USER 70:70
