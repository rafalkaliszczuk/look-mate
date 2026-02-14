view: sample_view {
  sql_table_name: my_table ;;

  # This is a comment to check if lkml.parse sees it
  dimension: id {
    primary_key: yes
    type: string
    sql: ${TABLE}.id ;;
  }

  dimension: name {
    type: string
    sql: ${TABLE}.name ;;
    hidden: yes
  }

  measure: total_amount {
    type: sum
    sql: ${TABLE}.amount ;;
  }
}

view: another_view {
  label: "Another View"

  dimension_group: created {
    type: time
    timeframes: [raw, time, date, week, month]
    sql: ${TABLE}.created_at ;;
  }
}
