# ExGenT replication package: Java 17, PRISM 4.9, Scala 2.12.20, Choco 4.0.0, Python 3.12.
#   docker build -t exgent .
#   docker run --rm exgent                                  # hashes, rq5 and fig4 checks
#   docker run --rm exgent python3 tools/check.py prism     # re-run every recorded PRISM model
FROM eclipse-temurin:17-jdk-noble

RUN apt-get update \
 && apt-get install -y --no-install-recommends python3 python3-venv git curl ca-certificates \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /work/exgent
COPY . .

# Python packages at the versions used (validation/stage4/requirements.txt).
RUN python3 -m venv /opt/venv && /opt/venv/bin/pip install --no-cache-dir -r validation/stage4/requirements.txt
ENV PATH=/opt/venv/bin:$PATH

# PRISM 4.9 from its GitHub release; bootstrap.py checks the SHA-256 pinned in
# validation/dependencies.json and only downloads files that are missing.
RUN mkdir -p validation/tools \
 && curl -fsSL -o validation/tools/prism.tar.gz \
      https://github.com/prismmodelchecker/prism/releases/download/v4.9/prism-4.9-linux64-x86.tar.gz \
 && echo "529c525d90c4aa954e9ddd4206e9dbc7f8838f1172e915d2a91b64103071385d  validation/tools/prism.tar.gz" | sha256sum -c - \
 && mkdir -p /work/step5_tools && cp validation/tools/prism.tar.gz /work/step5_tools/

# TCOF and AFCEns at the pinned revisions, then the pinned toolchain and builds.
RUN python3 tools/fetch_third_party.py && python3 validation/bootstrap.py
ENV PRISM=/work/exgent/validation/tools/prism-4.9-linux64-x86/bin/prism

CMD ["sh", "-c", "python3 tools/check.py hashes && python3 tools/check.py rq5 && python3 tools/check.py fig4"]
