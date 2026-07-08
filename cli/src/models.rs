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
    pub value: String,
    pub investment: String,
    pub profit: String,
    pub total_return: Option<String>,
}

#[derive(Deserialize, Debug)]
pub struct Day {
    pub contribution: String,
    pub fee: String,
    pub value: String,
}

#[derive(Deserialize, Debug)]
pub struct DataRow {
    pub year: Option<i32>,
    pub month: Option<i32>,
    pub day: Option<i32>,
    pub contribution: String,
    pub fee: String,
    pub value: String,
    pub investment: String,
    pub profit: String,
    pub total_return: String,
    pub change: String,
    pub period_return: String,
    pub profit_ytd: String,
    pub return_ytd: String,
}

impl DataRow {
    pub fn date(&self) -> String {
        let mut date = self.year.map(|y| y.to_string()).unwrap_or_default();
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
    pub mean: DataRow,
}

#[derive(Deserialize, Debug)]
pub struct Report {
    pub currency: Currency,
    pub data: Vec<DataRow>,
    pub aggregations: Aggregation,
}
