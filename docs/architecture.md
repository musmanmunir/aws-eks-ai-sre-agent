# Architecture

## Overview

The AWS EKS AI SRE Agent consists of the following components:

1. FastAPI Agent API
2. AI Agent
3. MCP Server
4. RAG Pipeline
5. Vector Database
6. AWS Infrastructure
7. Amazon EKS
8. Prometheus and Grafana
9. Argo CD

## Incident Investigation Workflow

1. User submits an incident-related question.
2. Agent receives the request through FastAPI.
3. Agent retrieves relevant operational documentation using RAG.
4. Agent invokes appropriate MCP tools.
5. MCP tools collect infrastructure information.
6. Agent analyzes the collected information.
7. Agent returns findings and remediation recommendations.

## Infrastructure

AWS infrastructure will be provisioned using Terraform.

## Deployment

Kubernetes applications will be managed using Argo CD.
