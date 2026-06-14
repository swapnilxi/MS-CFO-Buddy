# Use the official lightweight Python 3.10 image
FROM python:3.10-slim

# Set the working directory inside the container
WORKDIR /app

# Install the Python dependencies for the agent directly using pip
RUN pip install --no-cache-dir fastapi uvicorn pydantic python-dotenv requests langchain langchain-core

# Copy all the agent code (like server.py, main.py, tools, etc.) into the container
COPY . .

# Tell Docker this agent listens on port 8000 (as per the code in server.py)
EXPOSE 8000

# Start server using uvicorn rather than directly executing a non-blocking script
CMD ["uvicorn", "server:app", "--host", "0.0.0.0", "--port", "8000"] 