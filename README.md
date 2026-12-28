# AWS EKS AI SRE Agent

An AI-powered Site Reliability Engineering agent deployed on
Amazon EKS.

## Project Overview

The platform investigates infrastructure incidents using
AI, Retrieval-Augmented Generation (RAG), and Model Context
Protocol (MCP).

It integrates with AWS and Kubernetes to collect operational
information, investigate incidents, identify potential root
causes, and recommend remediation steps.

## Core Capabilities

- AI-powered incident investigation
- Kubernetes health analysis
- AWS infrastructure monitoring
- RAG-based operational knowledge retrieval
- MCP-based infrastructure tools
- Prometheus and Grafana observability
- GitOps deployment using Argo CD
- Infrastructure provisioning using Terraform

## Technology Stack

- AWS
- Amazon EKS
- Terraform
- Python
- FastAPI
- MCP
- RAG
- Docker
- Amazon ECR
- GitHub Actions
- Argo CD
- Prometheus
- Grafana

## Architecture

Architecture documentation: `docs/architecture.md`

## Project Status

Under development.

## Security

The initial agent will operate in read-only mode.
It will investigate infrastructure and recommend
remediation without modifying production resources.

## Deployment

Deployment instructions will be added as the project
progresses.

## Cleanup

Terraform teardown instructions will be documented
before AWS infrastructure is provisioned.
