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
    pub average_variance: String,
}

#[derive(Deserialize, Debug)]
pub struct Profit {
    pub raw: String,
    pub percent: String,
    pub variance: String,
    pub ytd: String,
    pub ytd_percent: String,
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
    pub variance: String,
}

#[derive(Deserialize, Debug)]
pub struct Report {
    pub data: Vec<Row>,
}
