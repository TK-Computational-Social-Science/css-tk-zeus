# Zeus Lab image: one image per release (decision: the image is the release environment of 04, 3.7).
# Built from a commit of balint-integration; the tag names the commit, so a push never changes a running system.
#   docker build -f deploy/Dockerfile -t zeus-lab:$(git rev-parse --short HEAD) .
#   docker build -f deploy/Dockerfile --build-arg WITH_R=1 -t zeus-lab:<sha>-r .     # with R, for the literature workflow
FROM python:3.12-slim

ARG WITH_R=0
RUN apt-get update && apt-get install -y --no-install-recommends git curl ca-certificates postgresql-client \
    && if [ "$WITH_R" = "1" ]; then \
         apt-get install -y --no-install-recommends r-base-core r-cran-httr r-cran-jsonlite r-cran-dplyr \
           r-cran-purrr r-cran-tibble r-cran-tidyr r-cran-xml2 r-cran-matrix r-cran-curl r-cran-pdftools; \
       fi \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /opt/zeus
COPY python/ python/
COPY platform/ platform/
COPY contracts/ contracts/
COPY examples/ examples/
COPY tools/ tools/
COPY prompts/ prompts/
COPY models.yaml ./
COPY deploy/ deploy/
RUN pip install --no-cache-dir -e python -e "platform[postgres]"
# Levente's workflow at its pin, for R jobs (needs network at build time; without it R jobs are unavailable)
RUN python tools/fetch_literature_workflow.py code || echo "literature workflow not fetched"

# The containers run as the host user (docker compose: user: "${UID}:${GID}"), so files in the mounted
# folders belong to that user and no sudo is needed anywhere.
ENV ZEUS_LAB_CONTRACTS=/opt/zeus/contracts PYTHONUNBUFFERED=1
EXPOSE 8100 8200 15100
CMD ["zeus-lab", "--help"]
