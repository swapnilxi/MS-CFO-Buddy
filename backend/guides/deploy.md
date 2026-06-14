# Full Architecture Deployment Guide: Fargate + ALB + API Gateway

This guide covers the complete deployment of your entire workspace, including the `starva-fe` (React/Next.js frontend), `starva-be` (FastAPI backend), and the `cfobuddy_agent` (Python Agent backend). 

## Architecture Overview
1. **Amazon ECR:** Stores your 3 Docker images.
2. **Amazon VPC:** Provides a secure private network for your containers.
3. **Application Load Balancer (ALB):** Routes HTTP traffic to your Frontend, Backend, and Agent containers.
4. **AWS Fargate (ECS):** Runs your 3 containers without managing servers.
5. **API Gateway:** Manages WebSocket connections and proxies them securely through a VPC Link to your Backend via the ALB.

---

## Phase 1: Containerize All Three Applications

Create a `Dockerfile` in each of your three project folders.

### 1. `starva-fe/Dockerfile` (Frontend)
Create this file inside the `starva-fe` folder:
```dockerfile
# starva-fe/Dockerfile
FROM node:18-alpine AS builder
WORKDIR /app
COPY package*.json ./
RUN npm install
COPY . .
RUN npm run build

FROM node:18-alpine
WORKDIR /app
COPY --from=builder /app/.next ./.next
COPY --from=builder /app/public ./public
COPY --from=builder /app/node_modules ./node_modules
COPY --from=builder /app/package.json ./package.json

EXPOSE 3000
CMD ["npm", "start"]
```

### 2. `starva-be/Dockerfile` (FastAPI Backend)
Create this file inside the `starva-be` folder (uses Poetry based on your pyproject.toml):
```dockerfile
# starva-be/Dockerfile
FROM python:3.10-slim

WORKDIR /app
RUN pip install --no-cache-dir poetry

COPY pyproject.toml poetry.lock* ./
RUN poetry config virtualenvs.create false \
    && poetry install --no-interaction --no-ansi --no-root

COPY . .

EXPOSE 8000
# Update the import path if your app object is located elsewhere
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

### 3. `cfobuddy_agent/Dockerfile` (Agent Backend)
Create this file inside the `cfobuddy_agent` folder:
```dockerfile
# cfobuddy_agent/Dockerfile
FROM python:3.10-slim

WORKDIR /app

# Assuming you create a requirements.txt for the agent. 
# If not, generate one or replace this with pip install commands.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8001
# Update based on how your agent server starts (e.g., python server.py or uvicorn)
CMD ["python", "server.py"] 
```

---

## Phase 2: Push Images to Amazon ECR

1. Open AWS Console -> **Elastic Container Registry (ECR)**.
2. Click **Create repository** and create **three** private repositories:
   - `starva-fe-repo`
   - `starva-be-repo`
   - `cfobuddy-agent-repo`
3. Click into each repository, click **View push commands**, and run the 4 provided commands in your terminal (make sure your terminal is navigated to the respective folder for each build).

---

## Phase 3: Setup VPC & Networking

1. Open AWS Console -> **VPC** -> **Create VPC**.
2. Select **VPC and more**.
   - Name tag: `starva-vpc`
   - IPv4 CIDR: `10.0.0.0/16`
   - Availability Zones: 2
   - Public subnets: 2
   - Private subnets: 2
   - NAT gateways: 1 AZ (Required so private containers can download ECR images).
3. Click **Create VPC**.

### Create Security Groups (EC2 -> Security Groups)
1. **ALB Security Group (`alb-sg`)**: Allow Inbound HTTP (Port 80) and HTTPS (Port 443) from Anywhere (`0.0.0.0/0`).
2. **Containers Security Group (`fargate-sg`)**: Allow Inbound Custom TCP on ports `3000`, `8000`, and `8001` with the Source set to the `alb-sg`. This ensures only the load balancer can talk to your apps.

---

## Phase 4: Target Groups and Application Load Balancer

### 1. Create Target Groups (EC2 -> Target Groups)
Create three target groups. **Crucial:** For all 3, Set Target type to **IP addresses** and VPC to `starva-vpc`.
1. **Frontend TG:** Name: `tg-frontend`, Protocol: HTTP, Port: `3000`.
2. **Backend TG:** Name: `tg-backend`, Protocol: HTTP, Port: `8000`, Health Check path: `/health` (ensure this exists).
3. **Agent TG:** Name: `tg-agent`, Protocol: HTTP, Port: `8001`.

### 2. Create the ALB
1. Go to **EC2** -> **Load Balancers** -> **Create Application Load Balancer**.
2. Name: `starva-alb`.
3. Scheme: **Internet-facing** (to allow standard HTTP access to the frontend).
4. Network: `starva-vpc` -> Select both **Public Subnets**.
5. Security Group: Select `alb-sg`.
6. Listener: Port 80 -> Default forwarding to `tg-frontend`.

### 3. Configure ALB Routing Rules
Once the ALB is created, click it -> **Listeners and rules** -> Click the Port 80 listener.
1. Add Rule 1: IF Path is `/api/*` or `/ws/*` -> THEN Forward to `tg-backend`.
2. Add Rule 2: IF Path is `/agent/*` -> THEN Forward to `tg-agent`.

---

## Phase 5: Deploy to AWS Fargate (ECS)

### 1. Create Cluster
1. Go to **ECS** -> **Create cluster**. Name it `starva-cluster`. Choose AWS Fargate.

### 2. Create Task Definitions
Create a new task definition for each app. For all three, use Infrastructure: **Fargate**, OS: **Linux/X86_64**.
1. **Frontend Task:** Add container -> grab `starva-fe-repo` ECR URI -> map port 3000.
2. **Backend Task:** Add container -> grab `starva-be-repo` ECR URI -> map port 8000.
3. **Agent Task:** Add container -> grab `cfobuddy-agent-repo` ECR URI -> map port 8001.

### 3. Create Services
Go to your `starva-cluster` -> **Create Service**. Do this 3 times:
1. **Compute:** Launch Type (Fargate).
2. **Task Definition:** Select the respective task definition.
3. **Service Name:** `svc-frontend`, `svc-backend`, `svc-agent`.
4. **Networking:** Select `starva-vpc`, select **Private Subnets**, apply `fargate-sg`.
5. **Load balancing:** Select ALB, select `starva-alb`, attach the specific container port to its respective Target Group (`tg-frontend`, `tg-backend`, `tg-agent`).

---

## Phase 6: API Gateway + VPC Link (For WebSockets)

Because ALB drops idle WebSockets, we put API Gateway in front of the WebSocket backend.

### 1. Create a VPC Link
1. Go to **API Gateway** -> **VPC links** -> **Create**.
2. Select **VPC link for REST APIs/WebSockets**.
3. Name it `starva-ws-vpc-link` -> Target: Select `starva-alb`.

### 2. Create the WebSocket API
1. Go to **API Gateway** -> **Create API** -> **WebSocket API**.
2. Route Selection Expression: `$request.body.action` (Standard).
3. Add routes: `$connect`, `$disconnect`, and `$default`.
4. **Integrations:** For each route:
   - Integration Type: **VPC Link**.
   - Select `starva-ws-vpc-link`.
   - Endpoint URL: `http://<YOUR-ALB-INTERNAL-DNS-NAME>/ws` (Use the ALB's DNS name. Ensure your backend accepts WS connections at this path).
5. **Deploy:** Click Deploy API, create a stage (`prod`). You will receive a `wss://` URL.

---

## Phase 7: Environment Variables
Now that everything is deployed, you have two URLs:
1. **ALB Public DNS:** `http://starva-alb-[...].elb.amazonaws.com` (Serves your React app, REST API, and Agent HTTP calls).
2. **API Gateway WSS URL:** `wss://[...].execute-api.[region].amazonaws.com/prod`

Update your Next.js `.env` configuration to use the ALB DNS for standard requests, and the WSS URL for the WebSocket logic. Re-build the frontend Docker image, push it to ECR, and update the ECS Frontend service to pull the new version.
