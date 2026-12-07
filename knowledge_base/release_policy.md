---
policy_id: NW-ENG-001
title: Production Release Policy
department: Engineering
priority: critical
version: 1
---

# Northwind Production Release Policy

## Purpose

Ensure production software releases are safe,
reviewed, and properly authorised.

## Rules

### Rule 1: Friday Releases

All production deployments performed on Fridays
require approval from the designated on-call
engineer.

Without approval, the deployment must not proceed.

### Rule 2: Automated Testing

All production deployments must pass the
required automated test suite.

### Rule 3: Code Review

Production changes must receive an approved
code review before deployment.

### Rule 4: Critical Systems

Changes affecting billing, payments, or
customer data require additional review.

### Rule 5: Deployment Documentation

Every production deployment must have a
documented change summary and rollback plan.

## Exceptions

Exceptions require explicit approval from
the designated engineering authority.

## Enforcement

Unapproved Friday deployments must be escalated
to the engineering manager.