use reqwest::Client as RClient;
use url::Url;

use crate::{
    client::requests::PutEntry,
    errors::RequestError,
    models::{Portfolio, Report},
};

mod requests;

const PATH: &str = "http://127.0.0.1:8000";

type Error = RequestError<reqwest::Error>;
type Result<T> = std::result::Result<T, Error>;

pub struct Client {
    base_path: String,
    client: RClient,
}

impl Default for Client {
    fn default() -> Self {
        Self {
            base_path: PATH.to_string(),
            client: RClient::builder().build().unwrap(),
        }
    }
}

impl Client {
    pub async fn get_portfolio(&self, portfolio: &str) -> Result<Portfolio> {
        let url = format!("{}/v1/portfolio/{portfolio}", self.base_path);
        let url = Url::parse(&url).map_err(|source| RequestError::InvalidUrl { url, source })?;
        Ok(self
            .client
            .get(url)
            .send()
            .await?
            .error_for_status()?
            .json::<Portfolio>()
            .await?)
    }

    pub async fn delete_portfolio(&self, portfolio: &str) -> Result<()> {
        let url = format!("{}/v1/portfolio/{portfolio}", self.base_path);
        let url = Url::parse(&url).map_err(|source| RequestError::InvalidUrl { url, source })?;
        self.client.delete(url).send().await?.error_for_status()?;
        Ok(())
    }

    pub async fn put_portfolio_amount(
        &self,
        portfolio: &str,
        amount: f32,
        date: &str,
    ) -> Result<()> {
        self.put_portfolio_entry(portfolio, "amount", amount, date)
            .await
    }

    pub async fn put_portfolio_contribution(
        &self,
        portfolio: &str,
        amount: f32,
        date: &str,
    ) -> Result<()> {
        self.put_portfolio_entry(portfolio, "contribution", amount, date)
            .await
    }

    pub async fn get_report(&self, portfolio: &str, period: Option<String>) -> Result<Report> {
        let url = format!("{}/v1/portfolio/{portfolio}/report", self.base_path);
        let url = Url::parse(&url).map_err(|source| RequestError::InvalidUrl { url, source })?;

        let mut request = self.client.get(url);
        if let Some(period) = period {
            request = request.query(&[("period", &period)]);
        }

        Ok(request.send().await?.json::<Report>().await?)
    }

    async fn put_portfolio_entry(
        &self,
        portfolio: &str,
        entry: &str,
        amount: f32,
        date: &str,
    ) -> Result<()> {
        let url = format!("{}/v1/portfolio/{portfolio}/{entry}/{date}", self.base_path);
        let url = Url::parse(&url).map_err(|source| RequestError::InvalidUrl { url, source })?;

        let _ = self
            .client
            .put(url)
            .json(&PutEntry { amount })
            .send()
            .await?
            .error_for_status()?;

        Ok(())
    }
}
