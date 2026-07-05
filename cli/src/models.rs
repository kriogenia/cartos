#![allow(dead_code)]

use serde::Deserialize;

#[allow(clippy::upper_case_acronyms)]
#[derive(Deserialize, Debug)]
pub enum Currency {
    EUR,
}

impl Currency {
    pub fn symbol(self) -> &'static str {
        match self {
            Self::EUR => "€",
        }
    }
}

#[derive(Deserialize, Debug)]
pub struct Portfolio {
    pub name: String,
    pub creation_date: String,
    pub currency: Currency,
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
pub struct Day {
    pub contribution: String,
    pub charge: String,
    pub amount: String,
}

#[derive(Deserialize, Debug)]
pub struct Row {
    pub contribution: String,
    pub charge: String,
    pub value: String,
    pub investment: String,
    pub profit: Profit,
}

#[derive(Deserialize, Debug)]
pub struct DataRow {
    pub year: i32,
    pub month: Option<i32>,
    pub day: Option<i32>,
    pub contribution: String,
    pub charge: String,
    pub value: String,
    pub investment: String,
    pub profit: Profit,
}

impl DataRow {
    pub fn date(&self) -> String {
        let mut date = self.year.to_string();
        if let Some(month) = self.month {
            date = format!("{date}-{month:02}");
            if let Some(day) = self.day {
                date = format!("{date}-{day:02}");
            }
        }
        date
    }
}

#[derive(Deserialize, Debug)]
pub struct Aggregation {
    pub mean: Row,
}

#[derive(Deserialize, Debug)]
pub struct Report {
    pub data: Vec<DataRow>,
    pub aggregations: Aggregation,
    pub currency: Currency,
}
