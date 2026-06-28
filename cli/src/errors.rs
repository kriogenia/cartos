use console::style;
use miette::Diagnostic;
use reqwest::StatusCode;
use std::error::Error;
use thiserror::Error;

#[derive(Debug, Diagnostic, Error)]
pub enum RequestError<E: Error> {
    #[error(transparent)]
    #[diagnostic(code = "failed connection")]
    FailedConnection(E),
    #[error(transparent)]
    #[diagnostic(code = "failed request")]
    FailedRequest(E),
    #[error("wrong portfolio name")]
    #[diagnostic(code = "not found")]
    NotFound(E),
    #[error("invalid date ({}), format must be YYYY-MM-DD", style(date).underlined().cyan())]
    #[diagnostic(code = "invalid date")]
    InvalidDate { date: String },
    #[error("resulting url is not correct ({})", style(url).underlined().cyan())]
    #[diagnostic(code = "invalid url")]
    InvalidUrl {
        url: String,
        source: url::ParseError,
    },
    #[error(transparent)]
    #[diagnostic(code = "redirect")]
    Redirect(E),
    #[error(transparent)]
    #[diagnostic(code = "timeout")]
    Timeout(E),
    #[error(transparent)]
    #[diagnostic(code = "unknown request error")]
    Unknown(E),
}

impl From<reqwest::Error> for RequestError<reqwest::Error> {
    fn from(value: reqwest::Error) -> Self {
        dbg!(&value);
        if value.is_status() {
            match value.status() {
                Some(StatusCode::NOT_FOUND) => RequestError::NotFound(value),
                _ => RequestError::FailedRequest(value),
            }
        } else if value.is_redirect() {
            RequestError::Redirect(value)
        } else if value.is_timeout() {
            RequestError::Timeout(value)
        } else if value.is_connect() {
            RequestError::FailedConnection(value)
        } else {
            RequestError::Unknown(value)
        }
    }
}
