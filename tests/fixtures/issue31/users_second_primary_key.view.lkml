view: users {
  label: "Users"
  dimension: added_pk {
    primary_key: yes
    type: string
    description: "New primary key"
  }
  dimension: existing_pk {
    primary_key: yes
    type: string
    description: "Existing primary key"
  }
  measure: total_sales {
    type: sum
    description: "Total sales"
  }
}
