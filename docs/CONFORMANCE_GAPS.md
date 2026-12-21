# Unilingua conformance gaps

99 cases x 7 targets.

| case | python | js | ts | java | rust | c | cpp |
|---|---|---|---|---|---|---|---|
| 01_print_literals | ok | ok | ok | ok | ok | ok | ok |
| 02_arithmetic | ok | ok | ok | ok | ok | ok | ok |
| 03_division | ok | ok | ok | ok | ok | ok | ok |
| 04_strings | ok | ok | ok | ok | ok | ok | ok |
| 05_print_sum | ok | ok | ok | ok | ok | ok | ok |
| 06_if_chain | ok | ok | ok | ok | ok | ok | ok |
| 07_logic | ok | ok | ok | ok | ok | ok | ok |
| 08_bool_values | ok | ok | ok | ok | ok | ok | ok |
| 09_while | ok | ok | ok | ok | ok | ok | ok |
| 10_for_range | ok | ok | ok | ok | ok | ok | ok |
| 11_for_each | ok | ok | ok | ok | ok | ok | ok |
| 12_break_continue | ok | ok | ok | ok | ok | ok | ok |
| 13_nested_loops | ok | ok | ok | ok | ok | ok | ok |
| 14_lists | ok | ok | ok | ok | ok | ok | ok |
| 15_list_sum_loop | ok | ok | ok | ok | ok | ok | ok |
| 16_functions | ok | ok | ok | ok | ok | ok | ok |
| 17_recursion | ok | ok | ok | ok | ok | ok | ok |
| 18_void_functions | ok | ok | ok | ok | ok | ok | ok |
| 19_globals_read | ok | ok | ok | ok | ok | ok | ok |
| 20_class_basic | ok | ok | ok | ok | ok | ok | ok |
| 21_class_instances | ok | ok | ok | ok | ok | ok | ok |
| 22_class_strings | ok | ok | ok | ok | ok | ok | ok |
| 23_typed_set | ok | ok | ok | ok | ok | ok | ok |
| 24_float_math | ok | ok | ok | ok | ok | ok | ok |
| 25_string_compare | ok | ok | ok | ok | ok | ok | ok |
| 26_comments | ok | ok | ok | ok | ok | ok | ok |
| 27_mem_helpers | ok | ok | ok | ok | ok | ok | ok |
| 28_string_lists | ok | ok | ok | ok | ok | ok | ok |
| 29_modulo_negative | ok | ok | ok | ok | ok | ok | ok |
| 30_while_break | ok | ok | ok | ok | ok | ok | ok |
| 31_return_string | ok | ok | ok | ok | ok | ok | ok |
| 32_return_bool | ok | ok | ok | ok | ok | ok | ok |
| 33_return_float | ok | ok | ok | ok | ok | ok | ok |
| 34_list_param | ok | ok | ok | ok | ok | ok | ok |
| 35_gcd | ok | ok | ok | ok | ok | ok | ok |
| 36_loop_concat | ok | ok | ok | ok | ok | ok | ok |
| 37_nested_calls_in_print | ok | ok | ok | ok | ok | ok | ok |
| 38_empty_list_append | ok | ok | ok | ok | ok | ok | ok |
| 39_python_only_import | ok | . | . | . | . | . | . |
| 40_python_only_pointer | ok | . | . | . | . | . | . |
| 41_python_only_slices_dicts | ok | . | . | . | . | . | . |
| 42_list_param_mutation | ok | ok | ok | ok | ok | ok | ok |
| 43_object_sharing | ok | ok | ok | ok | ok | ok | ok |
| 44_nested_lists | ok | ok | ok | ok | ok | ok | ok |
| 45_list_of_objects | ok | ok | ok | ok | ok | ok | ok |
| 46_method_reads_global | ok | ok | ok | ok | ok | ok | ok |
| 47_ctor_reads_global | ok | ok | ok | ok | ok | ok | ok |
| 48_object_param_mutation | ok | ok | ok | ok | ok | ok | ok |
| 49_class_list_field | ok | ok | ok | ok | ok | ok | ok |
| 50_build_and_return_list | ok | ok | ok | ok | ok | ok | ok |
| 51_nested_index_assign | ok | ok | ok | ok | ok | ok | ok |
| 52_loop_var_scope | ok | ok | ok | ok | ok | ok | ok |
| 53_end_and_length_names | ok | ok | ok | ok | ok | ok | ok |
| 54_helper_name_clashes | ok | ok | ok | ok | ok | ok | ok |
| 55_arg_is_element_of_mutated_list | ok | ok | ok | ok | ok | ok | ok |
| 56_string_coercion | ok | ok | ok | ok | ok | ok | ok |
| 57_big_range | ok | ok | ok | ok | ok | ok | ok |
| 58_empty_list | ok | ok | ok | ok | ok | ok | ok |
| 59_empty_range | ok | ok | ok | ok | ok | ok | ok |
| 60_unicode | ok | ok | ok | ok | ok | ok | ok |
| 61_int_div_neg | ok | ok | ok | ok | ok | ok | ok |
| 62_floats | ok | ok | ok | ok | ok | ok | ok |
| 63_shortcircuit | ok | ok | ok | ok | ok | ok | ok |
| 64_keyword_names | ok | ok | ok | ok | ok | ok | ok |
| 65_mutual_recursion | ok | ok | ok | ok | ok | ok | ok |
| 66_early_return_void | ok | ok | ok | ok | ok | ok | ok |
| 67_list_value_eq | ok | ok | ok | ok | ok | ok | ok |
| 68_string_ops | ok | ok | ok | ok | ok | ok | ok |
| 69_shadow_global | ok | ok | ok | ok | ok | ok | ok |
| 70_nested_calls | ok | ok | ok | ok | ok | ok | ok |
| 71_multiline_text | ok | ok | ok | ok | ok | ok | ok |
| 72_object_list_fields | ok | ok | ok | ok | ok | ok | ok |
| 73_mixed_number_list | ok | ok | ok | ok | ok | ok | ok |
| 74_negative_positions | ok | ok | ok | ok | ok | ok | ok |
| 75_write_only_position | ok | ok | ok | ok | ok | ok | ok |
| 76_loop_bound_reads_mutated_list | ok | ok | ok | ok | ok | ok | ok |
| 77_loop_bounds_captured | ok | ok | ok | ok | ok | ok | ok |
| 78_argument_order | ok | ok | ok | ok | ok | ok | ok |
| 79_negative_exponent_runtime | ok | ok | ok | ok | ok | ok | ok |
| 80_list_concat | ok | ok | ok | ok | ok | ok | ok |
| 81_for_each_snapshot | ok | ok | ok | ok | ok | ok | ok |
| 82_exact_power_runtime | ok | ok | ok | ok | ok | ok | ok |
| 83_annotation_contract | ok | ok | ok | ok | ok | ok | ok |
| 84_mem_whole_numbers | ok | ok | ok | ok | ok | ok | ok |
| 85_number_identity | ok | ok | ok | ok | ok | ok | ok |
| 86_array_number_literal | ok | ok | ok | ok | ok | ok | ok |
| 87_widening_copy | ok | ok | ok | ok | ok | ok | ok |
| 88_alias_contract | ok | ok | ok | ok | ok | ok | ok |
| 89_sum_min_max | ok | ok | ok | ok | ok | ok | ok |
| 90_string_sharing | ok | ok | ok | ok | ok | ok | ok |
| 91_remainder_boundaries | ok | . | . | ok | ok | ok | ok |
| 92_nested_iteration_contract | ok | ok | ok | ok | ok | ok | ok |
| 93_number_equality_membership | ok | ok | ok | ok | ok | ok | ok |
| 94_range_materialized | ok | ok | ok | ok | ok | ok | ok |
| 95_bool_distinct | ok | ok | ok | ok | ok | ok | ok |
| 96_bool_array | ok | ok | ok | ok | ok | ok | ok |
| 97_cross_numeric_equality | ok | ok | ok | ok | ok | ok | ok |
| 98_range_extremes | ok | . | . | ok | ok | ok | ok |
| 99_nested_class_equality | ok | ok | ok | ok | ok | ok | ok |

## Failures by target

### python (0)

### js (0)

### ts (0)

### java (0)

### rust (0)

### c (0)

### cpp (0)
