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
