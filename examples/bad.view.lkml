# This file is intentionally "bad" to demonstrate linter rules
view: bad_view_one {
  # V001: Missing label or description
  sql_table_name: some_table ;;

  # D001: Primary key naming (missing _pk suffix)
  # D002: Missing description
  dimension: id {
    primary_key: yes
    type: string
    sql: ${TABLE}.id ;;
  }

  # N001: Not snake_case (PascalCase)
  # D002: Missing description
  dimension: UserName {
    type: string
    sql: ${TABLE}.user_name ;;
  }

  # M002: Missing description
  # M003: Missing value format
  # N001: Not snake_case (camelCase)
  measure: totalRevenue {
    type: sum
    sql: ${TABLE}.revenue ;;
  }

  # M001: Missing type; M003 does not infer a numeric type
  measure: untyped_revenue {
    sql: ${TABLE}.revenue ;;
    description: "Revenue with no declared aggregation type"
  }
}

# V002: Second view in the same file
view: bad_view_two {
  label: "Second View"

  # V003: Multiple primary keys
  dimension: first_pk {
    primary_key: yes
    type: string
    sql: ${TABLE}.first_id ;;
    description: "First PK"
  }

  dimension: second_pk {
    primary_key: yes
    type: string
    sql: ${TABLE}.second_id ;;
    description: "Second PK"
  }
}

explore: bad_explore {
  # N001: join name not snake_case
  join: OrderItems {
    sql_on: ${bad_view_one.id} = ${OrderItems.user_id} ;;
    relationship: many_to_one
  }
}
