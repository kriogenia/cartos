#![allow(dead_code)]

use serde::Deserialize;

#[derive(Deserialize)]
pub struct Portfolio {
    pub name: String,
    pub creation_date: String,
    pub currency: String,
    pub amount: String,
    pub investment: String,
    pub profit: String,
    pub profit_percent: Option<String>,
}

#[derive(Deserialize, Debug)]
pub struct Profit {
    pub amount: String,
    pub variance: String,
    pub pct: String,
    pub variance_pct: String,
    pub ytd: String,
    pub ytd_pct: String,
}

#[derive(Deserialize, Debug)]
pub struct Row {
    pub year: i32,
    pub month: Option<i32>,
    pub day: Option<i32>,
    pub contribution: String,
    pub charge: String,
    pub value: String,
    pub investment: String,
    pub profit: Profit,
}

#[derive(Deserialize, Debug)]
pub struct Report {
    pub data: Vec<Row>,
}
