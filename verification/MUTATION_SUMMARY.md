# Mutation results

18 independent faults detected out of 18. Each corresponding normal case first passed in a clean reference workspace. Each fault changes one behavior, is parsed, and runs only its listed target case in a fresh copy. A timeout or interpreter crash cannot qualify. The complete 36 cases are run separately on the reference and its equivalent rewrite.

| ID | Behavior changed | Target check | Result |
|---:|---|---|---|
| 1 | Reset the high water at a second begin | test_14_frozen_high | [detected](mutations/m01/test.log) |
| 2 | Omit first live writes on an empty start | test_15_zero_source | [detected](mutations/m02/test.log) |
| 3 | Count rows instead of retaining the source key | test_16_sparse_ids | [detected](mutations/m03/test.log) |
| 4 | Allow a zero page | test_17_invalid_page | [detected](mutations/m04/test.log) |
| 5 | Cut off the final bounded row | test_18_page_boundary | [detected](mutations/m05/test.log) |
| 6 | Read one extra row under contention | test_19_parallel_page | [detected](mutations/m06/test.log) |
| 7 | Commit cursor before publishing a page | test_20_trigger_rollback | [detected](mutations/m07/test.log) |
| 8 | Commit journal before dual write | test_21_online_rollback | [detected](mutations/m08/test.log) |
| 9 | Truncate binary floats | test_22_exact_books | [detected](mutations/m09/test.log) |
| 10 | Ignore online credits | test_23_late_replay | [detected](mutations/m10/test.log) |
| 11 | Forget missing copies | test_24_partial_difference | [detected](mutations/m11/test.log) |
| 12 | Accept cancelling cent differences | test_25_offsets_hide_drift | [detected](mutations/m12/test.log) |
| 13 | Drop parent from equality | test_26_parent_identity | [detected](mutations/m13/test.log) |
| 14 | Drop unexpected rows | test_27_extra_and_missing | [detected](mutations/m14/test.log) |
| 15 | Repair resets the canary selection | test_28_repair_replay | [detected](mutations/m15/test.log) |
| 16 | Allow duplicate day selection | test_31_bad_route | [detected](mutations/m16/test.log) |
| 17 | Route all days on first canary | test_32_canary | [detected](mutations/m17/test.log) |
| 18 | Rollback disables shadow writes | test_34_rollback | [detected](mutations/m18/test.log) |
