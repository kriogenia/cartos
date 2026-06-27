use console::style;
use miette::Diagnostic;
use std::error::Error;
use thiserror::Error;

#[derive(Debug, Diagnostic, Error)]
pub enum RequestError<E: Error> {
    #[error(transparent)]
    #[diagnostic(code = "failed connection")]
    FailedConnection(E),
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
        if value.is_redirect() {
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
