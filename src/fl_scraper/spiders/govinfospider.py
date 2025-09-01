import scrapy
from fl_scraper.http import SeleniumRequest
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import StaleElementReferenceException
import re
import datetime
import json
from tqdm import tqdm


class GovInfoSpider(scrapy.Spider):
    name = 'govinfo'
    visited = set()

    def start_requests(self):
        self.visited.add('')
        yield SeleniumRequest(url='https://www.govinfo.gov', callback=self.parse_search)

    def parse_search(self, response):
        """
        Parse the landing page and initial search
        """
        driver = response.request.meta['driver']

        with open('keywords.json') as f:
            keywords = json.load(f)

        keywords_iterable = tqdm(keywords)
        keywords_iterable.set_description('keywords')
        for keyword in keywords_iterable:

            # Look up keyword from the Code of Federal Regulations or US Code
            search_input = driver.find_element(By.XPATH, '//section[@class="search-input-pane basic"]//input[@type="text"]')
            search_input.send_keys(Keys.CONTROL, 'a')
            search_input.send_keys(Keys.BACKSPACE)
            search_str = 'collection:(CFR OR USCODE) AND {}'.format(keyword)
            search_input.send_keys(search_str)
            search_button = WebDriverWait(driver, 10).until(
                EC.element_to_be_clickable((By.XPATH, '//section[@class="search-input-pane basic"]//button[@type="button"]'))
            )
            driver.execute_script("arguments[0].click();", search_button)

            # Parse through this page and all pages
            # Website has 10000 result limit, can't get results after that
            # With the default 10-results per page, limits us to 1000 pages
            page_iterable = tqdm(range(1000))
            page_iterable.set_description(keyword)
            for page in page_iterable:

                WebDriverWait(driver, 10).until(
                    EC.presence_of_element_located((By.CLASS_NAME, 'result-item'))
                )

                # Find `Text` buttons and links
                text_buttons = driver.find_elements(By.XPATH, '//li[@class="results-row"]//p[@class="rendition-button-group"]//a[contains(@href, ".htm")]')
                i = 0
                while i < len(text_buttons):
                    text_button = text_buttons[i]
                    try:
                        text_link = text_button.get_attribute('href')
                        if text_link not in self.visited:
                            self.visited.add(text_link)
                            yield response.follow(text_link, callback=self.parse_text)
                        i += 1
                    except StaleElementReferenceException:
                        text_buttons = driver.find_elements(By.XPATH, '//li[@class="results-row"]//p[@class="rendition-button-group"]//a[contains(@href, ".htm")]')

                # Find `XML` buttons and links
                xml_buttons = driver.find_elements(By.XPATH, '//li[@class="results-row"]//p[@class="rendition-button-group"]//a[contains(@href, ".xml")]')
                i = 0
                while i < len(xml_buttons):
                    xml_button = xml_buttons[i]
                    try:
                        xml_link = xml_button.get_attribute('href')
                        if xml_link not in self.visited:
                            self.visited.add(xml_link)
                            yield response.follow(xml_link, callback=self.parse_xml)
                        i += 1
                    except StaleElementReferenceException:
                        xml_buttons = driver.find_elements(By.XPATH, '//li[@class="results-row"]//p[@class="rendition-button-group"]//a[contains(@href, ".xml")]')

                # Find next page (if it exists)
                next_button = driver.find_elements(By.XPATH, '//nav[@class="pagination-controls"]//li[@class="page-item"]/a[@class="page-link"][span[@aria-hidden="true"]="Next"]')
                if next_button:
                    while True:
                        try:
                            next_button = next_button[0]
                            driver.execute_script("arguments[0].scrollIntoView();", next_button)
                            driver.execute_script("arguments[0].click();", next_button)
                            break
                        except StaleElementReferenceException:
                            next_button = driver.find_elements(By.XPATH, '//nav[@class="pagination-controls"]//li[@class="page-item"]/a[@class="page-link"][span[@aria-hidden="true"]="Next"]')
                else:
                    break
            
    def parse_text(self, response):
        """
        Parse the text in the result. Generally text is United States Code
        """
        # Get text
        text = ''
        for p in response.xpath('//p[contains(@class, "statutory-body")]'):
            p_text = p.xpath('string(.)').get()
            text += p_text

        # Get extra data
        source = response.selector.xpath('//span[@style="font-weight:bold;font-size:12pt;"]/text()').get()
        context_parts = response.selector.xpath('//span[@style="font-size:10pt"]/text()').getall()
        context_parts = context_parts[:-1] # Remove publishing information
        context = ' // '.join(context_parts)

        yield {
            'text': text,
            'metadata': {
                'date_downloaded': datetime.datetime.now().strftime("%m%d%y %H:%M:%S"),
                'site_url': response.url,
                'extra_data': {
                    'source': source,
                    'context': context
                }
            },
        }
    
    def parse_xml(self, response):
        """
        Parse the XML in the result. Generally XML is Code of Federal Regulations
        """
        # Get text
        text = ''
        for p in response.selector.xpath('//P'):
            p_text = p.xpath('string(.)').get()
            text += p_text

        # Get extra data
        ancestors = response.selector.xpath('//ANCESTORS/PARENT')
        context_parts = []
        for ancestor in ancestors:
            ancestor_heading = ancestor.xpath('@HEADING').get()
            ancestor_text = ancestor.xpath('text()').get()
            context_parts.append(f'{ancestor_heading}: {ancestor_text}')
        context = ' // '.join(context_parts)

        # Clean text by removing extra whitespace
        text = re.sub(r'\s+', ' ', text).strip()

        yield {
            'text': text,
            'metadata': {
                'date_downloaded': datetime.datetime.now().strftime("%m%d%y %H:%M:%S"),
                'site_url': response.url,
                'extra_data': {
                    'source': 'Code of Federal Regulations',
                    'context': context
                }
            },
        }