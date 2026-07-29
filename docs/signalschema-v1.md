What is a Signal?

Definition

A Signal is the smallest unit of intelligence within the Signal Intelligence platform.

A signal represents a meaningful observation extracted from structured or unstructured data that may indicate a business event, market trend, operational issue, buying behavior, competitive movement, or emerging opportunity.

Signals are the fundamental building blocks from which insights, predictions, recommendations, alerts, and strategic decisions are generated.

Signals do not represent raw data. They represent interpreted evidence.

⸻

Design Principles

Every signal must:

* Be generated from one or more data sources.
* Contain supporting evidence.
* Include a confidence score.
* Be traceable to its origin.
* Be machine-readable.
* Be explainable to a human.
* Be reusable by any intelligence engine.

⸻

Signal Lifecycle

Raw Data
      │
      ▼
Signal Detection
      │
      ▼
Classification
      │
      ▼
Validation
      │
      ▼
Scoring
      │
      ▼
Storage
      │
      ▼
Consumption

⸻

Signal Sources (Version 1)

The platform currently supports signals derived from:

* Reddit discussions
* Public recruiting communities
* Industry news
* Product reviews
* User-generated content

Future versions may include:

* ATS events
* CRM events
* Email activity
* Calendar events
* Customer support conversations
* Internal recruiting metrics
* Sales activity

⸻

Core Philosophy

The platform does not collect posts.

The platform collects signals.

Raw information becomes valuable only after it has been transformed into structured, explainable intelligence.

⸻

Why Signals Exist

Signals exist to answer questions such as:

* What is changing?
* Why is it changing?
* Who is affected?
* How important is it?
* What evidence supports this?
* What action should be taken?
* How confident is the system?

⸻

One thing I’d add that most AI products don’t

At the very bottom of every specification, add this section:

Non-Goals

For example:

* A signal is not a Reddit post.
* A signal is not a lead.
* A signal is not an AI response.
* A signal is not a dashboard widget.
* A signal is not a recommendation.

A signal is interpreted evidence from which those things can be created.

⸻

I also want to make one architectural change before we go any further.

Let’s stop calling this document Signal Schema.

I’d rename it to:

Signal Object Specification (SOS) v1

Why?

Because this document is defining the core object of your entire platform, not just a JSON schema. The JSON schema will eventually be generated from this specification, but the specification itself is the canonical definition of what a Signal is.

That small distinction will make the architecture much cleaner as Signal Intelligence grows.