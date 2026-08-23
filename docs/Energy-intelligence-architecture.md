Signalcore Energy Intelligence Architecture v1.0

Status: Draft / Build Specification
Product: Signalcore
Domain: Global Energy Intelligence
Architecture principle: Detect → Validate → Classify → Connect → Interpret → Recommend

────────

1. Mission

Signalcore is an intelligence engine for continuously detecting, validating, connecting, and interpreting strategic changes across global energy markets.

Signalcore is not intended to be a generic energy-news aggregator or an LLM summarization layer.

The system converts heterogeneous public and enterprise information into traceable intelligence objects that answer:

1. What happened?
2. What is it?
3. Who and what are involved?
4. Where did it happen?
5. Is it isolated or part of a pattern?
6. Why does it matter?
7. What risks and opportunities does it create?
8. What should a decision-maker monitor or consider doing?

────────

2. Core Intelligence Pipeline

```text
GLOBAL ENERGY SOURCES
        |
        v
INGESTION
        |
        v
CANDIDATE SIGNAL
        |
        v
VALIDATION
        |
        v
CANONICAL SIGNAL
        |
        +----------------+
        |                |
        v                v
 CLASSIFICATION     ENTITY / EVENT
        |                |
        +--------+-------+
                 |
                 v
            SIGNAL GRAPH
                 |
       +---------+---------+
       |         |         |
       v         v         v
     TREND     MARKET   COMPETITIVE
     ENGINE    ENGINE     ENGINE
       |         |         |
       +---------+---------+
                 |
                 v
            IMPACT ENGINE
                 |
       +---------+---------+
       |         |         |
       v         v         v
      RISK   OPPORTUNITY  STRATEGIC
                           IMPLICATION
                 |
                 v
          RECOMMENDATION
                 |
       +---------+---------+
       |         |         |
       v         v         v
     ALERT     BRIEF      REPORT
```

────────

3. Architectural Layers

Layer 1 — Observation

Responsible for collecting and normalizing evidence.

Inputs may include:

• Company announcements
• Regulatory publications
• Government releases
• Financial disclosures
• Project announcements
• Procurement notices
• Industry publications
• Research reports
• Market data
• Job postings
• Public community/social sources

Primary output:

Signal

Layer 2 — Understanding

Determines what a signal represents.

Core dimensions:

• Sector
• Subsector
• Event type
• Entities
• Technology
• Geography
• Capacity
• Financial value
• Regulatory context

Primary outputs:

Classification, Entity, Event

Layer 3 — Intelligence

Connects individual signals into meaningful market intelligence.

Core capabilities:

• Signal clustering
• Trend detection
• Market analysis
• Competitive analysis
• Impact analysis
• Evidence aggregation

Primary outputs:

Trend, Market Summary, Competitive Intelligence, Impact Analysis

Layer 4 — Decision Support

Converts intelligence into usable decisions.

Outputs:

• Recommendations
• Alerts
• Executive briefs
• Market reports
• Optional newsletters

────────

4. Energy Domain Model

Signalcore’s core engine should remain as domain-agnostic as practical. Energy-specific knowledge belongs in a domain layer.

Primary sectors

• Power
• Oil & Gas
• Renewables
• Nuclear
• Energy Storage
• Hydrogen
• Energy Infrastructure
• Energy Technology

Initial subsectors

Power

• Generation
• Transmission
• Distribution
• Grid Services
• Retail

Renewables

• Solar
• Onshore Wind
• Offshore Wind
• Hydro
• Geothermal
• Bioenergy

Energy Storage

• Lithium-ion
• Flow Batteries
• Thermal Storage
• Pumped Hydro
• Compressed Air
• Long-duration Storage

Oil & Gas

• Upstream
• Midstream
• Downstream
• LNG
• Refining
• Petrochemicals

Energy Infrastructure

• Transmission
• Distribution
• Pipelines
• Terminals
• Ports
• Interconnectors
• EV Charging

The taxonomy should expand from observed data and customer requirements rather than attempting to model every energy concept in v1.

────────

5. Energy Event Model

Signalcore should classify events separately from categories.

Initial event types:

• Project Announcement
• Project Approval
• Project Financing
• Project Construction
• Project Commissioning
• Project Expansion
• Project Delay
• Project Cancellation
• Contract Award
• Procurement
• Acquisition
• Partnership
• Investment
• Divestment
• Capacity Addition
• Capacity Retirement
• Market Entry
• Market Exit
• Regulatory Change
• Policy Change
• Technology Deployment
• Technology Breakthrough
• Supply Disruption
• Demand Change
• Facility Expansion
• Facility Closure
• Price Change
• Production Change
• Trade Change

Example:

```json
{
  "sector": "renewables",
  "subsector": "solar",
  "event_type": "project_announcement",
  "capacity": "2 GW"
}
```

────────

6. Canonical Signal

The existing signal.schema.json remains the foundation.

The energy migration should make the source model source-agnostic.

Reddit is a source, not an architectural dependency.

A canonical signal should preserve:

• Stable signal ID
• Source identity
• Source URL
• Publisher/author when available
• Original content
• Metadata
• Creation and ingestion timestamps
• Validation state

Signalcore must preserve source lineage so downstream intelligence can always be traced back to evidence.

────────

7. Multidimensional Classification

Classification should not collapse all meaning into a single category.

A signal should be understood through multiple dimensions:

What happened?

event_type

Where?

geography

What sector?

sector / subsector

What technology?

technology

Who?

entities

How important?

impact

How certain?

confidence

This replaces the old recruiting-centric assumption that every signal must primarily represent a buyer, recruiting, product, or workforce event.

────────

8. Trend Intelligence

A trend is not a single signal.

The intended analytical progression is:

```text
EVENT
  ↓
SIGNAL
  ↓
SIGNAL CLUSTER
  ↓
TREND
  ↓
STRATEGIC IMPLICATION
```

The existing trend schema already supports several important capabilities:

• Strength
• Velocity
• Growth rate
• Signal count
• Time window
• Opportunities
• Risks
• Supporting signal IDs
• Supporting evidence
• Confidence

These should be retained.

Every material trend should be traceable to the signals supporting it.

────────

9. Market Intelligence

The Market Engine combines:

• Canonical signals
• Trends
• Entities
• Projects
• Regulation
• Technology
• Competitive movements

It should answer:

> What is changing in this energy market, why is it changing, and what does the change imply?

A market summary should contain:

• Executive summary
• Market overview
• Market activity
• Major trends
• Stakeholder dynamics
• Technology changes
• Operational challenges
• Competitive highlights
• Strategic opportunities
• Strategic risks
• Market outlook
• Supporting trend IDs
• Supporting signal IDs
• Confidence

The recruiting-centric buyer_behavior concept should become an optional or generalized stakeholder_dynamics concept.

────────

10. Competitive Intelligence

Competitive intelligence should describe strategic positioning rather than software feature comparison.

Relevant dimensions include:

• Capacity
• Project pipeline
• Geographic presence
• Technology exposure
• Capital expenditure
• Manufacturing capacity
• Partnerships
• Acquisitions
• Contracts
• Market entry
• Market exit
• Hiring
• Investment
• Divestment

The competitive engine should answer:

> How are organizations positioning themselves, and which strategic moves are changing the competitive landscape?

The existing competitor.schema.json should be generalized rather than discarded.

────────

11. Impact Analysis

Impact analysis is a new core capability for the energy version.

A material signal or trend should be evaluated across:

• Strategic impact
• Financial impact
• Operational impact
• Regulatory impact
• Market impact
• Infrastructure impact
• Competitive impact

Impact should be separated from confidence.

A signal can be highly consequential while evidence confidence remains moderate.

────────

12. Signal Scoring

Signalcore should eventually calculate a normalized signal priority score using multiple dimensions:

```text
Signal Priority =
    Impact
  × Novelty
  × Evidence Quality
  × Confidence
  × Strategic Relevance
```

Each component should be normalized.

Initial weights should not be hard-coded without empirical validation.

The scoring model should be calibrated against real energy signals and, eventually, customer feedback.

────────

13. Evidence and Lineage

Evidence lineage is a first-class architectural requirement.

The intended chain is:

```text
MARKET SUMMARY
      ↓
TREND
      ↓
SIGNALS
      ↓
SOURCE DOCUMENTS
```

Every material intelligence claim should be traceable to supporting evidence.

Signalcore should distinguish:

• Observed evidence
• Derived inference
• Recommendation

This prevents generated narrative from being confused with source facts.

────────

14. Confidence

Confidence represents certainty in the intelligence claim.

Confidence should consider factors such as:

• Source quality
• Source independence
• Evidence consistency
• Entity resolution quality
• Extraction confidence
• Cross-source corroboration

Confidence must not be treated as a substitute for evidence.

────────

15. Intelligence Object

The current intelligence object should become modular.

Core components:

• Signal — required
• Classification — required
• Audit — required

Optional analytical components:

• Entity Analysis
• Event Analysis
• Trend Analysis
• Market Analysis
• Competitive Intelligence
• Impact Analysis
• Recommendations
• Executive Brief
• Market Summary
• Newsletter

buyer_intent becomes an optional commercial-intelligence module rather than a universal requirement.

────────

16. Auditability

The existing audit model should be preserved and expanded over time.

Minimum audit concepts:

• Executed agents
• Execution order
• Validation passed
• Human review required
• Human review completed
• Pipeline version
• Orchestrator version
• Timestamps

The system should make it possible to explain how a final intelligence object was produced.

────────

17. Agent Architecture

Initial specialist agents:

1. Ingestion / Normalization Agent
2. Validation Agent
3. Classification Agent
4. Entity Resolution Agent
5. Event Extraction Agent
6. Trend Analysis Agent
7. Market Analysis Agent
8. Competitive Analysis Agent
9. Impact Analysis Agent
10. Recommendation Agent
11. Executive Brief Agent
12. Orchestrator

Agents should have narrow responsibilities and produce schema-validated outputs.

The Orchestrator assembles these outputs into the canonical intelligence object.

────────

18. MVP Scope

Do not attempt to cover every energy vertical immediately.

Initial focus

Power + Renewables + Energy Storage

Initial markets

• United States
• Europe
• United Kingdom
• China
• India
• Middle East
• Africa

Initial intelligence types

• Projects
• Investments
• Capacity
• Regulation
• Technology
• Companies
• Market trends

The architecture should remain extensible to oil & gas, nuclear, hydrogen, and additional markets.

────────

19. Initial Schema Migration

Generalize

• signal.schema.json
• classification.schema.json
• competitor.schema.json

Make modular

• intelligence-object.schema.json

Mostly preserve

• trend.schema.json
• market-summary.schema.json

Reposition

• buyer-intent.schema.json → optional commercial module

Add

• energy-taxonomy.json
• energy-entity.schema.json
• energy-event.schema.json
• impact-analysis.schema.json

────────

20. Product Direction

Signalcore should ultimately support three layers of value:

Signal Intelligence

“What just happened?”

Market Intelligence

“What is changing?”

Strategic Intelligence

“Why does it matter and what should we consider doing?”

This progression is the foundation for future enterprise products.

────────

21. Build-in-Public Strategy

Development should be documented publicly, primarily through LinkedIn.

Content should demonstrate actual engineering progress:

• Architecture decisions
• Schema redesign
• Energy taxonomy
• Real signal examples
• Signal scoring
• Trend detection
• Market intelligence outputs
• False positives and corrections
• Evidence lineage
• First customer use cases

The public narrative should emphasize building and validating a real intelligence system, not claiming finished expertise before the system and evidence justify it.

────────

22. Commercial Validation

Initial commercial motion:

```text
Public intelligence examples
        ↓
Free / low-cost intelligence brief
        ↓
Customized pilot
        ↓
Recurring intelligence monitoring
        ↓
Enterprise intelligence infrastructure
```

Pilot pricing should be validated through actual customer conversations and scope rather than assumed from the outset.

────────

23. Non-Goals for v1

Do not build:

• A generic AI chatbot
• A global news scraper without a defined intelligence purpose
• A massive energy ontology before real data exists
• A complex dashboard before the intelligence pipeline works
• Fully autonomous recommendations without evidence controls
• Arbitrary scoring weights without validation
• A dependency on a single data provider

The priority is high-quality intelligence objects, not feature count.

────────

24. Definition of Done for the First Milestone

The first technical milestone is complete when Signalcore can:

1. Ingest a real energy source.
2. Create a canonical signal.
3. Validate the signal.
4. Classify its sector, event, entities, technology, and geography.
5. Attach evidence.
6. Calculate confidence.
7. Detect related signals.
8. Produce a trend when sufficient evidence exists.
9. Generate market context.
10. Assess impact.
11. Produce a traceable recommendation.
12. Assemble the result into a validated intelligence object.

The resulting intelligence must be explainable from the underlying evidence.

────────

25. Guiding Principle

> **Signalcore does not exist to tell people more information. It exists to help them recognize meaningful change earlier and understand what that change means.**