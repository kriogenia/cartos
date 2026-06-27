use std::string::ParseError;

use clap::Args;
use console::style;
use reqwest::Url;
use serde::Deserialize;

use crate::{commands::MyCommand, errors::RequestError};

#[derive(Debug, Args)]
pub struct Command {
    /// Name of the portfolio
    #[arg()]
    name: String,
}

const PATH: &str = "http://127.0.0.1:8000/v1/portfolio";

#[derive(Deserialize)]
struct Portfolio {
    name: String,
    creation_date: String,
    currency: String,
    amount: String,
    investment: String,
    profit: String,
    profit_percent: Option<String>,
    average_variance: String,
}

impl MyCommand for Command {
    async fn run(self) -> miette::Result<()> {
        let url = format!("{}/{}", PATH, self.name);
        let url = Url::parse(&url)
            .map_err(|source| RequestError::<ParseError>::InvalidUrl { url, source })?;
        let portfolio = get(url).await?;

        let symbol = match portfolio.currency.as_ref() {
            "EUR" => "€",
            _ => "",
        };

        let profit: f32 = portfolio.profit.parse().expect("valid number");
        let profit_percent = portfolio.profit_percent.unwrap_or("-".to_string());
        let profit = match profit {
            0.0 => style(profit_percent),
            0.0.. => style(format!("+{profit_percent}{symbol}")).green(),
            ..0.0 => style(format!("-{profit_percent}{symbol}")).red(),
            _ => unreachable!("all ranges covered"),
        };

        println!();
        println!(
            "{} Portfolio {} {}",
            style(">").bold().cyan(),
            style(portfolio.name).bold().cyan(),
            style(format!("({})", portfolio.creation_date)).dim()
        );
        println!("  {:20}{:>8}{symbol}", "Current value:", portfolio.amount);
        println!("  {:20}{:>8}{symbol}", "Investment:", portfolio.investment);
        println!(
            "  {:20}{:>8}{symbol} ({profit})",
            "Profit:", portfolio.profit
        );
        println!(
            "  {:20}{:>8}{symbol}",
            "Monthly variance:", portfolio.average_variance
        );
        println!();

        Ok(())
    }
}

type Error = RequestError<reqwest::Error>;
async fn get(url: Url) -> Result<Portfolio, Error> {
    Ok(reqwest::get(url).await?.json::<Portfolio>().await?)
}
