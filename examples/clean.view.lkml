view: clean_view {
  label: "Clean View"
  sql_table_name: my_table ;;

  dimension: user_pk {
    primary_key: yes
    type: string
    sql: ${TABLE}.id ;;
    description: "Description"
  }

  measure: total_amount {
    type: sum
    sql: ${TABLE}.amount ;;
    description: "Description"
    value_format_name: usd
  }
}
