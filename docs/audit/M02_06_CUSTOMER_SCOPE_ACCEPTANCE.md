# M02.06 — Customer scope acceptance (review only)

Frozen parent: fe9b9ec4c07212aaec900b70c2e9eab72645773a (draft PR #66, successful Wave34.31 SQL evidence). This increment adds tests only and does not change production Java or SQL. Four cases assert required security behavior using two synthetic authenticated customer accounts. A red test is a defect observation, not an accepted result. Positive owner control must pass before interpreting isolation failures. The suite is not an exploit test against an external service. No production data, secrets, deployments or paid infrastructure.

Required next steps: inspect exact-head JDK11/17 Surefire results; retain failures; design owner-scoped repositories and transactional purchase/payment behavior; reject ambiguous legacy snapshot ownership rather than assign it arbitrarily; verify compatibility paths and JDBC equivalence. Do not merge or close security issues; independent AppSec/QA acceptance remains NOT RUN. Production NO-GO.
