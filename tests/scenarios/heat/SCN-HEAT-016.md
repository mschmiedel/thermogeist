# SCN-HEAT-016: Opening skips the positions without flow

**Spec:** CTL-025, CTL-033
**Test:** `tests/core/test_controller.py::test_rate_limit_counts_from_the_opening_point`

## Initial state
A heat-pump controller (10 % per 30 min) whose last output was 2 % (the room was too warm and
closed), opening point 10 %, the room now below its target with a feed-forward of 40 %.

## Steps
1. One controller step one minute later.

## Expected result
- The output is about 10.3 %: the rate limit counts from the opening point, not from 2 %.

## Why it matters
Without this the valve would crawl from 2 % to 10 % for up to 24 minutes without any water
flowing, while the room cools down.
