# Air-gapped CI image for the agent eval (used by templates/agent-eval.gitlab-ci.yml).
# Everything the job needs is installed at build time, so the job itself downloads nothing from the internet.
#
# Build (from the repo root) and push to your internal registry, e.g.:
#   docker build -t registry.company.internal/agent-eval:1 docker/
#   docker push registry.company.internal/agent-eval:1
# Then set that name as the `image` input default in templates/agent-eval.gitlab-ci.yml.
#
# All addresses below are placeholders (TODO): replace them with your own.
#
# ---------------------------------------------------------------------------------------------------
# WHAT THE IMAGE MUST CONTAIN (checklist)
# ---------------------------------------------------------------------------------------------------
#  Component           Version / name               Why / used by
#  ------------------  ---------------------------  -------------------------------------------------
#  Node.js             ^22.22.2 or ^24.15.0         promptfoo and Claude Code run on Node (promptfoo 0.127.0 requirement)
#  npm                 comes with Node              only at BUILD time, to install the two packages below
#  promptfoo           0.127.0, global install      `promptfoo eval` in the template; must be on PATH as `promptfoo`
#                                                   (same version as the kit's package-lock.json)
#  Claude Code         2.1.185, global install      runs the agent; must be on PATH as `claude`
#  Claude Code config  your air-gapped setup        so `claude` reaches your model (no secrets baked in)
#  Python 3            3.9 or newer, as `python3`   agent connection script, load_tests.py, gate.py
#                                                   (standard library only: NO pip packages needed)
#  git                 any recent                   `git clone` of the eval kit from the internal GitLab (HTTPS)
#  ca-certificates     + company CA certificate     HTTPS to the internal GitLab and LiteLLM
#  sh / bash           standard                     GitLab runs the job's script lines in a shell
#  coreutils           standard (mkdir, cp, mv, cat) used by the template's script steps
#  Agents' tool deps   per team                     anything an agent's .mcp.json starts (npx/uvx/python packages,
#                                                   CLIs); without them the agent has no tools
#
# Notes:
#  - The node:22 Debian image already includes npm, python3 (3.11), git, ca-certificates, bash and coreutils.
#    If you start from a different base image, install those yourself.
#  - Use a Debian/Ubuntu (glibc) base, not Alpine (musl). promptfoo's native parts are platform packages
#    (@libsql/linux-x64-gnu, @img/sharp-linux-x64), installed from the npm mirror at build time, so the mirror
#    must carry them. No compiler and no GitHub downloads are needed.
#  - Nothing is needed at run time from the internet. The only network access during the job is the internal
#    GitLab (to clone the kit), your model endpoint (agent) and LiteLLM (judge).
# ---------------------------------------------------------------------------------------------------

# Base image from your internal registry: a mirror of node:22 (Debian), which already has python3 and git.
# promptfoo 0.127.0 needs Node ^22.22.2 or ^24.15.0.
FROM registry.company.internal/library/node:22

# Trust the company's certificates (internal GitLab, LiteLLM).
# Put your CA certificate next to this Dockerfile as company-ca.crt.
COPY company-ca.crt /usr/local/share/ca-certificates/company-ca.crt
RUN update-ca-certificates
ENV NODE_EXTRA_CA_CERTS=/etc/ssl/certs/ca-certificates.crt

# promptfoo and Claude Code, from your internal npm mirror, at pinned versions.
# Keep promptfoo's version the same as in the kit's package-lock.json.
RUN npm config set registry https://nexus.company.internal/repository/npm/ \
 && npm install -g promptfoo@0.127.0 @anthropic-ai/claude-code@2.1.185 \
 && npm cache clean --force

# Claude Code: your existing air-gapped configuration, so `claude` reaches your model as it does for you.
# Don't bake passwords or keys into the image; pass them at run time as masked CI/CD variables.
# COPY <your claude config> <where your setup expects it>

# Add here whatever your agents' MCP servers / tools need (packages started by npx, uvx, python, ...).

# Nothing should try to reach the internet.
ENV PROMPTFOO_DISABLE_TELEMETRY=1 \
    PROMPTFOO_DISABLE_UPDATE=1 \
    PROMPTFOO_DISABLE_SHARING=1 \
    PROMPTFOO_DISABLE_REMOTE_GENERATION=1 \
    PROMPTFOO_PYTHON=python3 \
    DISABLE_AUTOUPDATER=1 \
    CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1 \
    IS_SANDBOX=1
