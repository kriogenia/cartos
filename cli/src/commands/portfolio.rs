use std::string::ParseError;

use clap::Args;
use reqwest::Url;

use crate::{commands::MyCommand, errors::RequestError};

#[derive(Debug, Args)]
pub struct Command {
    /// Name of the portfolio
    #[arg()]
    name: String,
}

const PATH: &str = "http://127.0.0.1:8000/v1/portfolio";

impl MyCommand for Command {
    async fn run(self) -> miette::Result<()> {
        let url = format!("{}/{}", PATH, self.name);
        let url = Url::parse(&url)
            .map_err(|source| RequestError::<ParseError>::InvalidUrl { url, source })?;
        let body = get(url).await?;
        println!("{body}");

        Ok(())
    }
}

type Error = RequestError<reqwest::Error>;
async fn get(url: Url) -> Result<String, Error> {
    Ok(reqwest::get(url).await?.text().await?)
}
