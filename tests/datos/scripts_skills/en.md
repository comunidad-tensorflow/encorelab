# Spec: Email alerts

**Version:** 1.0 | **Status:** Approved | **Date:** 2026-01-15

## 1. Summary
Send the user an email when someone comments on one of their documents, with a setting to turn it off.

## 2. Context and Motivation
**Problem:** users find out about the comments only when they come back to the application.
**Evidence:** 68% of the inactive users said in the survey that they did not know they had a comment.

## 3. Goals
- [ ] G-01: the email arrives < 2 min after the comment
- [ ] G-02: open rate ≥ 25%

## 4. Non-Goals (Out of Scope)
- NG-01: alerts on the phone, which are left for another version
- NG-02: alerts by SMS, outside this year's plan
- NG-03: advertising emails, which belong to the sales team

## 5. Users and Personas
**Primary:** a person with an active account, on any plan, who shares documents with their team.

## 6. Functional Requirements

### 6.1 Main Requirements

| ID | Requirement | Priority | Acceptance Criterion |
|----|-------------|----------|----------------------|
| RF-01 | The system must send an email when a comment is added | Must | Email received in < 2 min in 95 of 100 tests |
| RF-02 | The system must include a link to the document in the email | Must | The link opens the right document |
| RF-03 | The user must be able to turn the alerts off | Must | With the alerts off, no email arrives |
| RF-04 | The system must group the comments of the same hour in one email | Should | 5 comments in 1 h give 1 email |
| RF-05 | The user must be able to choose the time of the digest | Could | The digest arrives at the chosen time |

### 6.2 Main Flow (Happy Path)
1. User B comments on a document that belongs to user A
2. The system saves the comment and checks user A's setting
3. The system sends the email
4. User A opens the link and sees the comment

## 7. Non-Functional Requirements
| ID | Requirement | Target |
|----|-------------|--------|
| RNF-01 | Sending time | P95 < 2 min |

## 10. Integrations and Dependencies
| Dependency | Type | Impact if it is not available |
|------------|------|-------------------------------|
| Email service | Required | The emails wait in the queue |

## 11. Edge Cases and Error Handling
| Scenario | Trigger | Expected behavior |
|----------|---------|-------------------|
| EC-01: address that bounces | The service returns a bounce | The alerts are turned off and the application shows a message |
| EC-02: service unavailable | The service does not answer in 30 s | It tries again after 5 min and after one hour |
| EC-03: deleted comment | It is deleted before the email goes out | The email is not sent |
| EC-04: the same event twice | An error in the queue | Only one email is sent |

## 13. Rollout Plan
- **Strategy:** 10% of the accounts first
- **How to roll back:** turn the option off

## 14. Open Questions
| # | Question | Impact |
|---|----------|--------|
| OQ-01 | ⚠️ OPEN: does the digest use the user's time or the server's? | Medium |
