# zeus-forensic: the Forensic Metascience AI Toolkit's deterministic checks, for `python -m zeus.audit`.
#
# The toolkit is not copied into this repository (PolyForm Noncommercial with additional terms, see
# docs/audit/FORENSIC.md); it comes in as a named build context, a local checkout or a git URL:
#
#   docker build -f deploy/forensic/Dockerfile -t zeus-forensic \
#     --build-context toolkit=$HOME/src/forensic-metascience-ai-toolkit .
#
# Then, from a machine with the run folder:
#   ZEUS_FORENSIC_CMD="docker run --rm -i zeus-forensic" python -m zeus.audit runs/<run>
#
# The image reads JSON lines on stdin and writes JSON lines on stdout; it needs no network, no key and
# no volume. About 400 MB (no docling, torch, PDF readers or model SDKs: only the statistical tools).
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONPATH=/opt/toolkit/src
COPY deploy/forensic/requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt && rm /tmp/requirements.txt

COPY --from=toolkit src/forensic_metascience_ai_toolkit /opt/toolkit/src/forensic_metascience_ai_toolkit
COPY --from=toolkit LICENSE CITATION.cff /opt/toolkit/
COPY python/src/zeus/audit/forensic_batch.py /opt/zeus/forensic_batch.py

RUN useradd --create-home --uid 10001 forensic
USER forensic
WORKDIR /home/forensic
ENTRYPOINT ["python", "/opt/zeus/forensic_batch.py"]
