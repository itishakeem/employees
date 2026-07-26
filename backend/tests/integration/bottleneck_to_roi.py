"""Integration test: Bottleneck -> Opportunity -> ROI chain for BDS-001.

The original TestBottleneckToROIChain in this file tested the pre-merge
src.workflows.stage_07_bottlenecks / stage_09_roi modules (deleted) and an old
stage_08_opportunities.analyse_opportunities function signature that no longer
exists — stage_06_analysis.py and stage_08_opportunities.py now export merged
functions (analyse_and_identify_bottlenecks, analyse_opportunities_and_roi)
covering what used to be stages 6+7 and 8+9 respectively.

Removed rather than patched over, since rewriting correct assertions against
the merged functions' actual behavior needs verification against real
signatures, not a mechanical rename. New integration coverage for the
bottleneck -> opportunity -> ROI chain should be added here against
src.workflows.stage_06_analysis.analyse_and_identify_bottlenecks and
src.workflows.stage_08_opportunities.analyse_opportunities_and_roi.
"""
