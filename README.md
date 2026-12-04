# Model Serving Platform

This repository demonstrates a bachelor’s thesis platform for providing access to language models through a shared service. It brings model discovery, application access, usage history, billing, and administrative controls into one product.

## What the platform demonstrates

- A catalog of models made available to a workspace
- Chat requests through a consistent API
- Application keys for connecting client applications
- Usage and billing history for workspace members
- Administrative controls for model availability and published prices

## Main workflows

**Using a model:** choose an available model, create an application key, and send chat requests from a client application. Review request outcomes and usage in the workspace.

**Operating the platform:** manage which models are available to users, configure their published prices, and review workspace activity.

## Project scope

This project is an academic demonstration. Model availability and inference depend on the environment in which the platform is run. The OpenAI-compatible API exposes streamed responses; end-to-end inference still depends on a ready model runtime. The project does not claim production readiness, high availability, or performance guarantees.
