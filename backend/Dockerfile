FROM python:3.12-slim AS images

RUN apt-get update && apt-get install -y --no-install-recommends webp && rm -rf /var/lib/apt/lists/*
ADD https://raw.githubusercontent.com/neenza/leetcode-problems/16c26d1bcfdc17a0290f7083e86c4e9387b2e248/merged_problems.json /bank/merged_problems.json
COPY scripts/package_images.py /package_images.py
RUN python /package_images.py /bank/merged_problems.json /images


FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

ADD https://raw.githubusercontent.com/neenza/leetcode-problems/16c26d1bcfdc17a0290f7083e86c4e9387b2e248/merged_problems.json bank/merged_problems.json
COPY --from=images /images bank/images

COPY . .

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
