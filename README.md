# FinLaw-LLM-Scraper
US federal financial laws and regulations web scraper for financial LLM training data

Our primary source is `GovInfo.gov`, an information service for official publications from the US government. We scrape items from the **Code of Federal Regulations** and **United States Code** using financial-related keywords.

The keywords can be found in `keywords.json`. The initial list is parsed from the [Harvard Law School library](https://guides.library.harvard.edu/law/financialinstitutions).

## Configuration
Install [Firefox](https://www.mozilla.org/en-US/firefox/new/) and [geckodriver](https://github.com/mozilla/geckodriver/releases). Add both `.exe` to `PATH`.

Inside the virtual environment, run
> python -m spacy download en_core_web_sm

## Use
> scrapy crawl govinfo -O output.json --nolog