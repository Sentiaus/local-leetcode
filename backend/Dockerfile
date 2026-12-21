FROM python:3.12-slim AS images

RUN apt-get update && apt-get install -y --no-install-recommends webp && rm -rf /var/lib/apt/lists/*
ADD https://raw.githubusercontent.com/neenza/leetcode-problems/16c26d1bcfdc17a0290f7083e86c4e9387b2e248/merged_problems.json /bank/merged_problems.json
COPY scripts/package_images.py /package_images.py
RUN python /package_images.py /bank/merged_problems.json /images


FROM node:22-slim AS ui

WORKDIR /ui
COPY --from=frontend package.json package-lock.json ./
RUN npm ci --no-fund --no-audit
COPY --from=frontend index.html vite.config.ts tsconfig.json tsconfig.app.json tsconfig.node.json ./
COPY --from=frontend public public
COPY --from=frontend src src
RUN npm run build


FROM python:3.12-slim AS app

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

ADD https://raw.githubusercontent.com/neenza/leetcode-problems/16c26d1bcfdc17a0290f7083e86c4e9387b2e248/merged_problems.json bank/merged_problems.json
COPY --from=images /images bank/images
COPY --from=ui /ui/dist static

COPY . .

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]


FROM app AS test

COPY requirements-test.txt .
RUN pip install --no-cache-dir -r requirements-test.txt

CMD ["python", "-m", "pytest"]
