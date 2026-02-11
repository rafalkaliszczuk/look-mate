view: sample_view {
  sql_table_name: my_table ;;

  dimension: id {
    primary_key: yes
    type: string
    sql: ${TABLE}.id ;;
  }

  measure: total_amount {
    sql: ${TABLE}.amount ;;
  }
}
