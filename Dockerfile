FROM python:3.12-slim

WORKDIR /app

RUN pip install --no-cache-dir anthropic fastapi "uvicorn[standard]" pydantic

COPY script_rewriter.py .

ENV ANTHROPIC_MODEL=claude-sonnet-5

EXPOSE 8000

ENTRYPOINT ["python", "script_rewriter.py"]
CMD ["--serve"]
