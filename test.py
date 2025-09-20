from bs4 import BeautifulSoup
from time import sleep
import requests
from random import randint
from html.parser import HTMLParser
import urllib.parse
import json

USER_AGENT = {'User-Agent':'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/61.0.3163.100 Safari/537.36'}

class SearchEngine:
    def __init__(self, engine="yahoo"):
        self.engine = engine
        if engine == "yahoo":
            self.engine_url = "https://search.yahoo.com/search?p="
        elif engine == "duckduckgo":
            self.engine_url = "https://duckduckgo.com/?q="
        else:
            raise ValueError(f"Unsupported engine: {engine}")

    def search(self, query, doSleep=True):
        if self.engine == "duckduckgo":
            # Use static HTML endpoint for DuckDuckGo
            return self.duckduckgo_search(query, doSleep)
        if doSleep:
            sleep(randint(10, 100))
        temp_url = urllib.parse.quote_plus(query)
        url = self.engine_url + temp_url
        print(url)
        response = requests.get(url, headers=USER_AGENT)
        soup = BeautifulSoup(response.text, "html.parser")
        if self.engine == "yahoo":
            return self.scrape_yahoo_result(soup)
        # For other engines, add logic as needed

    def scrape_yahoo_result(self, soup):
        results = []
        seen = set()
        current_soup = soup
        while len(results) < 10:
            raw_results = current_soup.find_all("span", class_="fc-141414 d-b")
            for span in raw_results:
                a_tag = span.find_parent("a")
                if a_tag and a_tag.has_attr("href"):
                    link = a_tag["href"]
                    # Extract real URL if Yahoo redirect
                    if "RU=" in link:
                        real_url = link.split("RU=")[1].split("/RK=")[0]
                        real_url = urllib.parse.unquote(real_url)
                    else:
                        real_url = link
                    if real_url not in seen:
                        results.append(real_url)
                        seen.add(real_url)
                if len(results) == 10:
                    break
            if len(results) == 10:
                break
            # Try to find the 'Next' page link
            next_link = None
            next_a = current_soup.find("a", class_="next")
            if next_a and next_a.has_attr("href"):
                next_link = next_a["href"]
            if not next_link:
                break
            # Build full URL if needed
            if next_link.startswith("http"):
                next_url = next_link
            else:
                next_url = "https://search.yahoo.com" + next_link
            response = requests.get(next_url, headers=USER_AGENT)
            current_soup = BeautifulSoup(response.text, "html.parser")
        return results

    def scrape_duckduckgo_result(self, soup):
        # This method is for the JS-enabled page, which does NOT contain results in the HTML source.
        # DuckDuckGo results should be scraped from the static HTML endpoint instead.
        # For correct scraping, use duckduckgo_search and duckduckgo_scrape_search_result below.
        print("DuckDuckGo JS-enabled page does not contain results in HTML. Use static HTML endpoint.")
        return []

    def bulk_search_results(self, file_path):
        # Save results in chunks of 25 queries to avoid holding all in memory
        import os
        chunk_size = 20
        results = {}
        total_count = 0
        chunk_count = 0
        temp_files = []
        with open(file_path, 'r') as f:
            for line in f:
                query = line.strip()
                if query:
                    total_count += 1
                    print(f"Processing query {total_count}")
                    results[query] = self.search(query)
                    if total_count % chunk_size == 0:
                        temp_file = f"output/search_results_part{chunk_count+1}.json"
                        with open(temp_file, 'w') as tf:
                            json.dump(results, tf, indent=4)
                        temp_files.append(temp_file)
                        results = {}
                        chunk_count += 1
                        print("Sleeping for 2 minutes between batches...")
                        sleep(120)
            # Write any remaining results
            if results:
                temp_file = f"output/search_results_part{chunk_count+1}.json"
                with open(temp_file, 'w') as tf:
                    json.dump(results, tf, indent=4)
                temp_files.append(temp_file)
        # Merge all temp files into the final output
        merged_results = {}
        for temp_file in temp_files:
            with open(temp_file, 'r') as tf:
                part = json.load(tf)
                merged_results.update(part)
        output_file = 'output/search_results.json'
        with open(output_file, 'w') as f:
            json.dump(merged_results, f, indent=4)
        # Optionally, remove temp files
        for temp_file in temp_files:
            os.remove(temp_file)
        return

    def duckduckgo_search(self, query, doSleep=True):
        if doSleep:
            sleep(randint(10, 100))
        temp_url = urllib.parse.quote_plus(query)
        url = "https://html.duckduckgo.com/html/?q=" + temp_url
        print(url)
        response = requests.get(url, headers=USER_AGENT)
        soup = BeautifulSoup(response.text, "html.parser")
        return self.duckduckgo_scrape_search_result(soup)

    def duckduckgo_scrape_search_result(self, soup):
        results = []
        seen = set()
        for a in soup.find_all("a", class_="result__a"):
            href = a.get("href")
            if href and href not in seen:
                results.append(href)
                seen.add(href)
            if len(results) == 10:
                break
        print(results)
        return results

class SearchEngineEvaluator:

    def url_cleaner(self, url):
        # Remove URL parameters and fragments for cleaner comparison
        parsed_url = urllib.parse.urlparse(url)
        cleaned_url = f"{parsed_url.scheme}://{parsed_url.netloc}{parsed_url.path}"
        # Strip everything up to and including 'www.' if it exists
        www_index = cleaned_url.find('www.')
        if www_index != -1:
            cleaned_url = cleaned_url[www_index + 4:]
        # Remove trailing slash if present (but not if it's just the domain)
        if cleaned_url.endswith('/') and len(cleaned_url) > 1:
            cleaned_url = cleaned_url.rstrip('/')
        return cleaned_url
    
    def calculate_rho(self, diff, overlaps):
        if overlaps == 0 or overlaps == 1:
            return 0
        
        rho = 1 - ((6 * (diff)) / (overlaps * (overlaps**2 - 1)))
        return rho
    
    def calculate_metrics(self, target, predicted):
        # map with query as key and rank as value
        target_map = {}
        for i in range(len(target)):
            # print(self.url_cleaner(target[i]))
            target_map[self.url_cleaner(target[i])] = i+1
        
        overlaps = 0
        diff = 0
        for i in range(len(predicted)):
            pred = self.url_cleaner(predicted[i])
            print(self.url_cleaner(pred))
            if pred in target_map:
                # found overlap
                overlaps += 1
                # get ranks
                target_rank = target_map[pred]
                predicted_rank = i+1
                # calculate score
                diff += (target_rank - predicted_rank)**2

        rho = self.calculate_rho(diff, overlaps)
        return overlaps, overlaps*10, rho
    
    def evaluate(self, target_file, predicted_file):
        with open(target_file, 'r') as f:
            target_data = json.load(f)
            f.close()
        with open(predicted_file, 'r') as f:
            predicted_data = json.load(f)
            f.close()
        
        total_overlaps = 0
        total_overlap_percentage = 0
        total_rho = 0
        count = 0

        with open('output/hw2.csv', 'w') as f:
            print("Queries, Overlaps, Percent Overlap, Spearman Coefficient", file=f)
            i=0
            for query in target_data:
                i+=1
                if query in predicted_data:
                    target = target_data[query]
                    predicted = predicted_data[query]
                    overlaps, overlap_percentage, rho = self.calculate_metrics(target, predicted)
                    total_overlaps += overlaps
                    total_overlap_percentage += overlap_percentage
                    total_rho += rho
                    count += 1
                    print(f"Query: {query}\nOverlaps: {overlaps}, Overlap_Percentage: {overlap_percentage}, Rho: {rho}\n")
                    print(f"Query {i}, {overlaps}, {overlap_percentage}, {rho}\n", file=f)
            
            if count > 0:
                avg_overlaps = total_overlaps / count
                avg_percentage = total_overlap_percentage / count
                avg_rho = total_rho / count
                print(f"Average Overlaps: {avg_overlaps}, Average Precision: {avg_percentage}, Average Rho: {avg_rho}")
                print(f"Averages, {avg_overlaps}, {avg_percentage}, {avg_rho}", file=f)
            else:
                print("No matching queries found in both files.")

            f.close()
        

#############Driver code############
print("Google Search Results")
# SE = SearchEngine("duckduckgo")
Eval = SearchEngineEvaluator()

# SE.bulk_search_results("input/100QueriesSet2Copy.txt")

Eval.evaluate("input/Google_Result2.json", "output/hw2.json")
####################################