
"""
AI Lead Enrichment Agent
-----------------------
Researches companies already discovered by BuyerDiscoveryAgent.

Important:
- This agent does NOT send emails, WhatsApp messages, or make calls.
- Website details are treated as source evidence, not as verified facts.
- Extracted contact details are saved with is_verified=False.
- Existing Lead records are reused; this agent never creates duplicate Leads.
"""

import ipaddress
import re
import socket
import time
import urllib.error
import urllib.parse
import urllib.request

from datetime import datetime, timezone
from html.parser import HTMLParser

from sqlalchemy.orm import Session
from sqlalchemy import or_

from backend.models.models import AgentTask, Company, Contact, Lead


class _PageParser(HTMLParser):
    """Extract readable text and links from a web page."""

    def __init__(self):
        super().__init__()
        self.text_parts = []
        self.links = []
        self._skip_depth = 0

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)

        if tag in {"script", "style", "noscript", "svg"}:
            self._skip_depth += 1

        if tag == "a":
            href = attrs.get("href")
            if href:
                self.links.append(href)

    def handle_endtag(self, tag):
        if tag in {"script", "style", "noscript", "svg"} and self._skip_depth:
            self._skip_depth -= 1

    def handle_data(self, data):
        if not self._skip_depth and data and data.strip():
            self.text_parts.append(data.strip())


class _SearchResultParser(HTMLParser):
    """Extract DuckDuckGo search result titles and URLs."""

    def __init__(self):
        super().__init__()

        self.results = []
        self.current_href = None
        self.current_text = []
        self.in_result = False

    def handle_starttag(self, tag, attrs):

        if tag != "a":
            return

        attrs = dict(attrs)

        classes = attrs.get("class", "").split()

        if "result__a" in classes:

            self.current_href = attrs.get("href")
            self.current_text = []
            self.in_result = True

    def handle_data(self, data):

        if self.in_result and data.strip():

            self.current_text.append(data.strip())

    def handle_endtag(self, tag):

        if tag == "a" and self.in_result:

            title = " ".join(self.current_text).strip()

            if self.current_href and title:

                self.results.append({
                    "url": self.current_href,
                    "title": title
                })

            self.current_href = None
            self.current_text = []
            self.in_result = False



class LeadEnrichmentAgent:

    AGENT_NAME = "AI Lead Enrichment Agent"

    USER_AGENT = (
        "AISteelSalesAutomation/1.0 "
        "(B2B company research; respectful low-volume requests)"
    )

    MAX_PAGE_BYTES = 1_500_000
    REQUEST_TIMEOUT = 15
    MAX_PAGES_PER_COMPANY = 5
    REQUEST_DELAY_SECONDS = 1.0

    EMAIL_PATTERN = re.compile(
        r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b",
        re.IGNORECASE
    )

    PHONE_PATTERN = re.compile(
        r"(?<!\w)(?:\+?\d{1,3}[\s().-]?)?"
        r"(?:\d[\s().-]?){8,13}\d(?!\w)"
    )

    CONTACT_PATH_HINTS = (
        "contact",
        "about",
        "product",
        "service",
        "capability",
        "company",
        "manufacturing",
        "applications",
        "industries",
        "facilities",
        "infrastructure",
        "quality"
    )

    def normalize_text(self, value):

        if not value:
            return ""

        return re.sub(r"\s+", " ", str(value)).strip()

    def _safe_url(self, url):
        """
        Allow only public HTTP(S) hosts.
        Blocks localhost and private IP targets.
        """

        parsed = urllib.parse.urlparse(url)

        if parsed.scheme not in {"http", "https"}:
            raise ValueError(
                "Only HTTP/HTTPS company websites are allowed."
            )

        hostname = parsed.hostname

        if not hostname:
            raise ValueError("Website URL has no hostname.")

        if hostname.lower() in {
            "localhost",
            "localhost.localdomain"
        }:
            raise ValueError("Localhost website URLs are not allowed.")

        try:

            ip = ipaddress.ip_address(hostname)

            if not ip.is_global:
                raise ValueError(
                    "Private or non-public IP addresses are blocked."
                )

        except ValueError as exc:

            if "Private or non-public" in str(exc):
                raise

        try:

            addresses = socket.getaddrinfo(
                hostname,
                # parsed.port or 443
                parsed.port or (443 if parsed.scheme == "https" else 80)
            )

        except socket.gaierror as exc:

            raise ValueError(
                f"Website hostname could not be resolved: {exc}"
            )

        for item in addresses:

            resolved_ip = ipaddress.ip_address(item[4][0])

            if not resolved_ip.is_global:

                raise ValueError(
                    "Website resolves to a non-public IP address."
                )

        return url

    def normalize_website(self, website):

        website = self.normalize_text(website)

        if not website:
            return None

        if not website.startswith(("http://", "https://")):
            website = "https://" + website

        parsed = urllib.parse.urlparse(website)

        if not parsed.netloc:
            return None

        return urllib.parse.urlunparse(
            (
                parsed.scheme,
                parsed.netloc,
                parsed.path or "/",
                parsed.params,
                parsed.query,
                ""
            )
        )

    def _unwrap_search_url(self, url):
        """Convert DuckDuckGo redirect URLs into actual URLs."""

        if not url:
            return None

        try:
            # Parse the URL
            parsed = urllib.parse.urlparse(url)

            if parsed.username or parsed.password:
                raise ValueError(
                    "Website URLs containing credentials are not allowed."
    )

            # Reject URLs containing username or password
            if parsed.username or parsed.password:
                return None

            # Extract actual URL from DuckDuckGo redirect
            params = urllib.parse.parse_qs(parsed.query)

            if params.get("uddg"):
                url = params["uddg"][0]

            # Handle protocol-relative URLs
            elif url.startswith("//"):
                url = "https:" + url

            # Handle relative URLs
            elif url.startswith("/"):
                url = urllib.parse.urljoin(
                    "https://html.duckduckgo.com",
                    url
                )

            # Normalize the extracted URL
            normalized_url = self.normalize_website(url)

            if not normalized_url:
                return None

            # Validate the final URL
            return self._safe_url(normalized_url)

        except (ValueError, TypeError, urllib.error.URLError):
            return None

    def _is_excluded_search_domain(self, url):
        """Reject directories and social media as official website candidates."""

        excluded_domains = {
            "facebook.com",
            "linkedin.com",
            "instagram.com",
            "youtube.com",
            "x.com",
            "twitter.com",
            "wikipedia.org",
            "justdial.com",
            "indiamart.com",
            "tradeindia.com",
            "zaubacorp.com",
            "tofler.in",
            "glassdoor.com",
            "zoominfo.com",
            "crunchbase.com"
        }

        try:
            hostname = urllib.parse.urlparse(url).hostname or ""
            hostname = hostname.lower().removeprefix("www.")

            return any(
                hostname == domain or hostname.endswith("." + domain)
                for domain in excluded_domains
            )

        except Exception:
            return True


    def _company_name_match_score(self, company_name, title, url):
        """Estimate company-name relevance using multiple signals."""

        stop_words = {
            "pvt", "private", "limited", "ltd",
            "india", "company", "corporation",
            "inc", "llp", "the", "official",
            "website", "homepage", "group"
        }

        def get_tokens(value):
            tokens = re.findall(
                r"[a-z0-9]+",
                str(value or "").lower()
            )

            return {
                token for token in tokens
                if len(token) > 1 and token not in stop_words
            }

        company_tokens = get_tokens(company_name)

        title_tokens = get_tokens(title)
        url_tokens = get_tokens(url)

        if not company_tokens:
            return 0.0

        title_matches = company_tokens.intersection(title_tokens)
        url_matches = company_tokens.intersection(url_tokens)

        title_score = len(title_matches) / len(company_tokens)
        url_score = len(url_matches) / len(company_tokens)

        # Title is more important than URL.
        score = (title_score * 0.75) + (url_score * 0.25)

        # Single-token company names need stronger evidence.
        if len(company_tokens) == 1:
            token = next(iter(company_tokens))

            if token not in title_tokens:
                return 0.0

            score = 0.60

        return round(score, 2)


    def discover_company_website(
        self,
        company_name,
        city=None,
        state=None,
        country="India"
    ):
        """
        Discover possible official company websites
        using multiple search queries.

        Search results are candidates only.
        They are NOT verified official websites.
        """

        company_name = self.normalize_text(company_name)

        if not company_name:

            return {
                "website": None,
                "title": None,
                "score": 0,
                "query": None,
                "queries_checked": [],
                "candidates_found": 0,
                "error": "Company name is missing."
            }

        # ==========================================
        # STEP 1: BUILD MULTIPLE SEARCH QUERIES
        # ==========================================

        location = " ".join(
            filter(None, [city, state, country])
        ).strip()

        queries = [
            f'"{company_name}" official website',
            f'{company_name} company website India',
            f'{company_name} manufacturer India',
        ]

        if location:

            queries.extend([
                f'"{company_name}" {location} website',
                f'{company_name} company {location}'
            ])

        # Remove duplicate queries

        queries = list(dict.fromkeys(queries))

        search_url = "https://html.duckduckgo.com/html/"

        candidates = []
        queries_checked = []
        search_errors = []

        # ==========================================
        # STEP 2: EXECUTE SEARCH QUERIES
        # ==========================================

        for query in queries:

            queries_checked.append(query)

            try:

                request_url = (
                    search_url
                    + "?"
                    + urllib.parse.urlencode({
                        "q": query,
                        "kl": "in-en"
                    })
                )

                request = urllib.request.Request(
                    request_url,
                    headers={
                        "User-Agent": (
                            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                            "AppleWebKit/537.36 "
                            "Chrome/120.0 Safari/537.36"
                        ),
                        "Accept": "text/html",
                        "Accept-Language": "en-IN,en;q=0.9"
                    }
                )

                with urllib.request.urlopen(
                    request,
                    timeout=self.REQUEST_TIMEOUT
                ) as response:

                    http_status = response.status

                    raw = response.read(
                        self.MAX_PAGE_BYTES
                    )

                    html = raw.decode(
                        response.headers.get_content_charset()
                        or "utf-8",
                        errors="replace"
                    )

                if http_status not in (200, 202):

                    raise ValueError(
                        f"Search returned HTTP {http_status}"
                    )

                # ==================================
                # STEP 3: CHECK SEARCH BLOCKING
                # ==================================

                if (
                    "anomaly-modal" in html.lower()
                    or "captcha" in html.lower()
                ):

                    search_errors.append(
                        "Search engine returned a challenge."
                    )

                    continue

                # ==========================================
                # PARSE SEARCH RESULTS
                # ==========================================

                parser = _SearchResultParser()

                parser.feed(html)

                # Check whether results are available

                if not parser.results:

                    if http_status == 202:

                        search_errors.append(
                            "HTTP 202 received, but no search "
                            "results were found. Possible "
                            "bot challenge or temporary restriction."
                        )

                    else:

                        search_errors.append(
                            "Search response received, "
                            "but no recognizable results found."
                        )

                    continue

                # ==========================================
                # PROCESS SEARCH RESULTS
                # ==========================================

                for result in parser.results:

                    candidate_url = self._unwrap_search_url(
                        result.get("url")
                    )

                    title = self.normalize_text(
                        result.get("title")
                    )

                    if not candidate_url:
                        continue

                    if self._is_excluded_search_domain(
                        candidate_url
                    ):
                        continue

                    # ======================================
                    # COMPANY NAME MATCHING
                    # ======================================

                    score = self._company_name_match_score(
                        company_name,
                        title,
                        candidate_url
                    )

                    if score < 0.50:
                        continue

                    # ======================================
                    # SAVE WEBSITE CANDIDATE
                    # ======================================

                    candidates.append({

                        "website": candidate_url,

                        "title": title,

                        "score": round(score, 2),

                        "query": query

                    })

            except Exception as exc:

                search_errors.append(
                    f"{query}: {str(exc)[:200]}"
                )

                continue

            # Small delay between search requests

            time.sleep(1)

        # ==========================================
        # STEP 6: REMOVE DUPLICATE WEBSITES
        # ==========================================

        unique_candidates = {}

        for candidate in candidates:

            website = candidate["website"]

            parsed = urllib.parse.urlparse(website)

            domain = (parsed.hostname or "").lower()

            if not domain:
                continue

            existing = unique_candidates.get(domain)

            if (
                existing is None
                or candidate["score"] > existing["score"]
            ):

                unique_candidates[domain] = candidate

        candidates = list(
            unique_candidates.values()
        )

        # ==========================================
        # STEP 7: NO CANDIDATE FOUND
        # ==========================================

        if not candidates:

            if search_errors:

                error_message = (
                    "Search completed with errors. "
                    + " | ".join(search_errors[:3])
                )

            else:

                error_message = (
                    "Search results were received, "
                    "but no sufficiently relevant "
                    "website candidate was found."
                )

            return {

                "website": None,

                "title": None,

                "score": 0,

                "query": queries[0],

                "queries_checked": queries_checked,

                "candidates_found": 0,

                "search_errors": search_errors,

                "error": error_message
            }

        # ==========================================
        # STEP 8: SORT CANDIDATES
        # ==========================================

        candidates.sort(
            key=lambda item: item["score"],
            reverse=True
        )

        best = candidates[0]

        # ==========================================
        # STEP 9: RETURN BEST CANDIDATE
        # ==========================================

        return {

            "website": best["website"],

            "title": best["title"],

            "score": best["score"],

            "query": best["query"],

            "queries_checked": queries_checked,

            "candidates_found": len(candidates),

            "search_errors": search_errors,

            "error": None,

            "verification_status": "Unverified"
        }


    def _open_url(self, url):

        # Initial URL validation
        self._safe_url(url)

        request = urllib.request.Request(
            url,
            headers={
                "User-Agent": self.USER_AGENT,
                "Accept": "text/html,application/xhtml+xml"
            }
        )

        # Validate every redirect BEFORE following it
        class SafeRedirectHandler(urllib.request.HTTPRedirectHandler):

            def __init__(self, safe_url_callback):
                super().__init__()
                self.safe_url_callback = safe_url_callback

            def redirect_request(
                self,
                req,
                fp,
                code,
                msg,
                headers,
                newurl
            ):

                self.safe_url_callback(newurl)

                return super().redirect_request(
                    req,
                    fp,
                    code,
                    msg,
                    headers,
                    newurl
                )

        redirect_handler = SafeRedirectHandler(
            self._safe_url
        )

        opener = urllib.request.build_opener(
            redirect_handler
        )

        with opener.open(
            request,
            timeout=self.REQUEST_TIMEOUT
        ) as response:

            final_url = response.geturl()

            # Final URL validation
            self._safe_url(final_url)

            content_type = response.headers.get(
                "Content-Type",
                ""
            ).lower()

            if (
                "html" not in content_type
                and "xhtml" not in content_type
            ):
                return None, final_url

            raw = response.read(
                self.MAX_PAGE_BYTES + 1
            )

            if len(raw) > self.MAX_PAGE_BYTES:
                raw = raw[:self.MAX_PAGE_BYTES]

            charset = (
                response.headers.get_content_charset()
                or "utf-8"
            )

            html = raw.decode(
                charset,
                errors="replace"
            )

            return html, final_url



    def _extract_page_data(self, html, page_url):

        parser = _PageParser()

        parser.feed(html)

        page_text = self.normalize_text(
            " ".join(parser.text_parts)
        )

        emails = set(
            self.EMAIL_PATTERN.findall(page_text)
        )

        phones = set(
            self.PHONE_PATTERN.findall(page_text)
        )

        # Extract mailto and tel links.

        for link in parser.links:

            lower_link = link.lower()

            if lower_link.startswith("mailto:"):

                email_value = (
                    link[7:]
                    .split("?", 1)[0]
                    .strip()
                )

                if self.EMAIL_PATTERN.fullmatch(email_value):
                    emails.add(email_value)

            elif lower_link.startswith("tel:"):

                phone_value = urllib.parse.unquote(
                    link[4:]
                ).strip()

                if phone_value:
                    phones.add(phone_value)

        emails = {
            email.strip(".,;:()[]<>")
            for email in emails
            if not email.lower().endswith(
                (".png", ".jpg", ".jpeg", ".webp")
            )
        }

        phones = {
            self.normalize_text(phone)
            for phone in phones
            if len(re.sub(r"\D", "", phone)) >= 9
        }

        return {
            "url": page_url,
            "text": page_text[:12000],
            "emails": sorted(emails),
            "phones": sorted(phones),
            "links": parser.links
        }

    def _candidate_page_urls(self, base_url, links):

        parsed_base = urllib.parse.urlparse(base_url)

        root = (
            f"{parsed_base.scheme}://"
            f"{parsed_base.netloc}"
        )

        candidates = [base_url]

        for link in links:

            absolute = urllib.parse.urljoin(
                base_url,
                link
            )

            parsed = urllib.parse.urlparse(absolute)

            # Do not leave the company's original domain.

            candidate_host = (parsed.hostname or "").lower().removeprefix("www.")
            base_host = (parsed_base.hostname or "").lower().removeprefix("www.")

            if candidate_host != base_host:
                continue

            path = parsed.path.lower()

            if any(
                hint in path
                for hint in self.CONTACT_PATH_HINTS
            ):

                clean_url = urllib.parse.urlunparse(
                    (
                        parsed.scheme,
                        parsed.netloc,
                        parsed.path,
                        "",
                        "",
                        ""
                    )
                )

                candidates.append(clean_url)

        # Common website paths.

        for path in (
            "/contact",
            "/contact-us",
            "/about",
            "/about-us",
            "/products",
            "/services",
            "/manufacturing",
            "/capabilities",
            "/industries",
            "/quality"
        ):
            candidates.append(root + path)

        unique = []
        seen = set()

        for url in candidates:

            if url not in seen:

                seen.add(url)
                unique.append(url)

        return unique[:self.MAX_PAGES_PER_COMPANY]


    def research_website(self, website):

        website = self.normalize_website(website)

        if not website:

            return {
                "status": "Needs Research",
                "pages": [],
                "emails": [],
                "phones": [],
                "website": None,
                "description": None,
                "error": "No company website is available."
            }

        pages = []
        all_emails = set()
        all_phones = set()
        errors = []

        try:

            # ==========================================
            # STEP 1: OPEN MAIN WEBSITE
            # ==========================================

            html, final_url = self._open_url(website)

            if not html:

                raise ValueError(
                    "Website did not return an HTML page."
                )

            first_page = self._extract_page_data(
                html,
                final_url
            )

            pages.append(first_page)

            # ==========================================
            # STEP 2: FIND IMPORTANT COMPANY PAGES
            # ==========================================

            candidate_urls = self._candidate_page_urls(
                final_url,
                first_page["links"]
            )

            # ==========================================
            # STEP 3: RESEARCH ADDITIONAL PAGES
            # ==========================================

            for page_url in candidate_urls[1:]:

                time.sleep(self.REQUEST_DELAY_SECONDS)

                try:

                    page_html, resolved_url = self._open_url(
                        page_url
                    )

                    if not page_html:
                        continue

                    page_data = self._extract_page_data(
                        page_html,
                        resolved_url
                    )

                    pages.append(page_data)

                except Exception as exc:

                    errors.append(
                        f"{page_url}: {str(exc)[:250]}"
                    )

            # ==========================================
            # STEP 4: EXTRACT EMAILS AND PHONE NUMBERS
            # ==========================================

            for page in pages:

                all_emails.update(
                    page.get("emails", [])
                )

                all_phones.update(
                    page.get("phones", [])
                )

            # ==========================================
            # STEP 5: EXTRACT COMPANY DESCRIPTION
            # ==========================================

            combined_text = " ".join(
                page.get("text", "")
                for page in pages
                if page.get("text")
            )

            description = combined_text[:3000] or None

            # ==========================================
            # STEP 6: DETERMINE RESEARCH STATUS
            # ==========================================

            # if not description and not all_emails and not all_phones:

            #     research_status = "Insufficient Data"

            # elif errors or len(pages) == 1:

            #     research_status = "Partial"

            # else:

            #     research_status = "Completed"


            successful_pages = len(pages)

            has_useful_data = bool(
                description or all_emails or all_phones
            )

            if successful_pages == 0:

                research_status = "Failed"

            elif not has_useful_data:

                research_status = "Insufficient Data"

            elif errors:

                research_status = "Partial"

            else:

                research_status = "Completed"
            # ==========================================
            # STEP 7: RETURN RESEARCH RESULTS
            # ==========================================

            return {

                "status": research_status,

                "pages": [
                    page["url"]
                    for page in pages
                ],

                "emails": sorted(all_emails),

                "phones": sorted(all_phones),

                "website": final_url,

                "description": description,

                "error": (
                    " | ".join(errors)
                    if errors
                    else None
                )
            }

        except Exception as exc:

            return {

                "status": "Failed",

                "pages": [
                    page["url"]
                    for page in pages
                ],

                "emails": sorted(all_emails),

                "phones": sorted(all_phones),

                "website": website,

                "description": None,

                "error": str(exc)[:1000]
            }

    def _get_existing_contact(
        self,
        db,
        company_id,
        email=None,
        mobile=None
    ):

        query = db.query(Contact).filter(
            Contact.company_id == company_id
        )

        if email:

            existing = query.filter(
                Contact.email.ilike(email)
            ).first()

            if existing:
                return existing

        if mobile:

            digits = re.sub(r"\D", "", mobile)

            for contact in query.all():

                existing_digits = re.sub(
                    r"\D",
                    "",
                    contact.mobile or ""
                )

                if digits and existing_digits == digits:
                    return contact

        return None

    def _save_contacts(self, db, company, research):

        saved_count = 0

        emails = research.get("emails") or []
        phones = research.get("phones") or []

        # Save emails independently
        for email in set(emails):

            email = self.normalize_text(email).lower()

            if not email:
                continue

            existing = self._get_existing_contact(
                db,
                company.company_id,
                email=email
            )

            if existing:
                continue

            contact = Contact(
                company_id=company.company_id,
                contact_name=None,
                designation="General Company Contact",
                email=email,
                mobile=None,
                country_code=None,
                is_verified=False
            )

            db.add(contact)
            saved_count += 1

        # Save phone numbers independently
        for mobile in set(phones):

            mobile = self.normalize_text(mobile)

            if not mobile:
                continue

            existing = self._get_existing_contact(
                db,
                company.company_id,
                mobile=mobile
            )

            if existing:
                continue

            contact = Contact(
                company_id=company.company_id,
                contact_name=None,
                designation="General Company Contact",
                email=None,
                mobile=mobile,
                country_code=None,
                is_verified=False
            )

            db.add(contact)
            saved_count += 1

        return saved_count

    def _get_related_lead_id(self, db, company_id):

        lead = (
            db.query(Lead)
            .filter(Lead.company_id == company_id)
            .order_by(Lead.lead_id.asc())
            .first()
        )

        return lead.lead_id if lead else None


    def enrich_company(self, db, company):

        task = AgentTask(

            agent_name=self.AGENT_NAME,

            task_type="Company Website Research",

            related_lead_id=self._get_related_lead_id(
                db,
                company.company_id
            ),

            task_input={

                "company_id": company.company_id,

                "company_name": company.company_name,

                "website": company.website
            },

            task_status="Running",

            started_at=datetime.now(timezone.utc)
        )

        website_discovery = None

        try:
            db.add(task)
            db.flush()

            # ==========================================
            # STEP 1: WEBSITE DISCOVERY
            # ==========================================


            if not company.website:

                # website_discovery = self.discover_company_website(
                #     company.company_name
                # )
                website_discovery = self.discover_company_website(
                    company_name=company.company_name,
                    city=company.city,
                    state=company.state,
                    country=company.country or "India"
                )

                # if website_discovery.get("website"):
                #     company.website = website_discovery["website"]

            # ==========================================
            # STEP 2: WEBSITE RESEARCH
            # ==========================================

            research = self.research_website(
                company.website
            )

            # Add discovery information to research

            research["website_discovered"] = bool(
                website_discovery
                and website_discovery.get("website")
            )

            research["website_discovery_title"] = (
                website_discovery.get("title")
                if website_discovery else None
            )

            research["website_discovery_score"] = (
                website_discovery.get("score")
                if website_discovery else None
            )

            research["website_discovery_error"] = (
                website_discovery.get("error")
                if website_discovery else None
            )

            # ==========================================
            # STEP 3: UPDATE COMPANY INFORMATION
            # ==========================================

            if research.get("website"):

                company.website = research["website"]

            if research.get("description"):

                # company.company_description = (
                #     research["description"]
                # )
                if not company.company_description and research.get("description"):
                    company.company_description = research.get("description")

            # ==========================================
            # STEP 4: SAVE CONTACTS
            # ==========================================

            contact_count = self._save_contacts(
                db,
                company,
                research
            )

            # ==========================================
            # STEP 5: UPDATE RESEARCH STATUS
            # ==========================================

            company.research_status = research["status"]

            company.research_source = (
                ", ".join(research.get("pages") or [])
                or research.get("website")
                or "No source available"
            )

            company.researched_at = datetime.now(timezone.utc)

            # ==========================================
            # STEP 6: UPDATE TASK STATUS
            # ==========================================

            # task.task_status = (
            #     "Completed"
            #     if research["status"] in {
            #         "Completed",
            #         "Partial"
            #     }
            #     else "Failed"
            # )

            task.task_status = (
                "Failed"
                if research["status"] == "Failed"
                else "Completed"
            )

            task.task_output = {

                "company_id": company.company_id,

                "company_name": company.company_name,

                "research_status": research["status"],

                "website": company.website,

                "website_discovered": research.get(
                    "website_discovered",
                    False
                ),

                "website_candidate": (
                    website_discovery.get("website")
                    if website_discovery else None
                ),

                "website_verification_status": (
                    website_discovery.get("verification_status")
                    if website_discovery else None
                ),

                "website_discovery_title": research.get(
                    "website_discovery_title"
                ),

                "website_discovery_score": research.get(
                    "website_discovery_score"
                ),

                "website_discovery_error": research.get(
                    "website_discovery_error"
                ),

                "pages_checked": research.get("pages", []),

                "emails_found": len(
                    research.get("emails", [])
                ),

                "phones_found": len(
                    research.get("phones", [])
                ),

                "contacts_saved": contact_count,

                "email_values": research.get("emails", []),

                "phone_values": research.get("phones", []),

                "error": research.get("error")
            }

            task.error_message = research.get("error")

            task.completed_at = datetime.now(timezone.utc)

            # ==========================================
            # STEP 7: DATABASE COMMIT
            # ==========================================

            db.commit()

            return {

                "company_id": company.company_id,

                "company_name": company.company_name,

                "research_status": company.research_status,

                "website": company.website,

                "website_discovered": research.get(
                    "website_discovered",
                    False
                ),

                "website_candidate": (
                    website_discovery.get("website")
                    if website_discovery else None
                ),

                "website_verification_status": (
                    website_discovery.get("verification_status")
                    if website_discovery else None
                ),


                "website_discovery_title": research.get(
                    "website_discovery_title"
                ),

                "website_discovery_score": research.get(
                    "website_discovery_score"
                ),

                "website_discovery_error": research.get(
                    "website_discovery_error"
                ),

                "pages_checked": research.get("pages", []),

                "emails_found": len(
                    research.get("emails", [])
                ),

                "phones_found": len(
                    research.get("phones", [])
                ),

                "contacts_saved": contact_count,

                "error": research.get("error")
            }

        except Exception as exc:

            # ==========================================
            # STEP 8: ERROR HANDLING
            # ==========================================

            db.rollback()

            company.research_status = "Failed"

            company.researched_at = datetime.now(timezone.utc)

            failed_task = AgentTask(

                agent_name=self.AGENT_NAME,

                task_type="Company Website Research",

                related_lead_id=self._get_related_lead_id(
                    db,
                    company.company_id
                ),

                task_input={

                    "company_id": company.company_id,

                    "company_name": company.company_name,

                    "website": company.website
                },

                task_status="Failed",

                error_message=str(exc)[:2000],

                started_at=datetime.now(timezone.utc),

                completed_at=datetime.now(timezone.utc)
            )

            db.add(failed_task)

            db.commit()

            return {

                "company_id": company.company_id,

                "company_name": company.company_name,

                "research_status": "Failed",

                "website": company.website,

                "website_discovered": bool(
                    website_discovery
                    and website_discovery.get("website")
                ),

                "error": str(exc)[:1000]
            }



    def run(
        self,
        db: Session,
        company_id=None,
        limit=25,
        force=False
    ):
        """
        Enrich one company or a batch of companies.

        By default, only companies that are not successfully
        researched are selected.

        force=True allows deliberate reprocessing.
        """

        # ==========================================
        # STEP 1: VALIDATE LIMIT
        # ==========================================

        try:
            limit = int(limit)

        except (TypeError, ValueError):
            raise ValueError(
                "Limit must be a valid integer."
            )

        if limit < 1 or limit > 100:
            raise ValueError(
                "Limit must be between 1 and 100."
            )

        # ==========================================
        # STEP 2: VALIDATE COMPANY ID
        # ==========================================

        if company_id is not None:

            try:
                company_id = int(company_id)

            except (TypeError, ValueError):
                raise ValueError(
                    "Company ID must be a valid integer."
                )

            if company_id <= 0:
                raise ValueError(
                    "Company ID must be greater than zero."
                )

        # ==========================================
        # STEP 3: VALIDATE FORCE
        # ==========================================

        if not isinstance(force, bool):
            raise ValueError(
                "Force must be a boolean value."
            )

        # ==========================================
        # STEP 4: BUILD COMPANY QUERY
        # ==========================================

        query = db.query(Company)

        if company_id is not None:

            query = query.filter(
                Company.company_id == company_id
            )

        elif not force:

            query = query.filter(
                or_(
                    Company.research_status.is_(None),

                    Company.research_status.in_([
                        "",
                        "Pending",
                        "Needs Research",
                        "Insufficient Data",
                        "Partial",
                        "Failed"
                    ])
                )
            )

        # ==========================================
        # STEP 5: SELECT COMPANIES
        # ==========================================

        companies = (
            query
            .order_by(Company.company_id.asc())
            .limit(
                1 if company_id is not None else limit
            )
            .all()
        )

        if company_id is not None and not companies:

            raise ValueError(
                f"Company ID {company_id} was not found."
            )

        # ==========================================
        # STEP 6: PROCESS COMPANIES
        # ==========================================

        results = []

        for company in companies:

            try:
                result = self.enrich_company(
                    db,
                    company
                )

                results.append(result)

            except Exception as exc:

                results.append({

                    "company_id": company.company_id,

                    "company_name": company.company_name,

                    "research_status": "Failed",

                    "website": company.website,

                    "contacts_saved": 0,

                    "error": str(exc)[:1000]

                })

        # ==========================================
        # STEP 7: CALCULATE STATUS COUNTS
        # ==========================================

        completed_count = sum(
            1
            for item in results
            if item.get("research_status") == "Completed"
        )

        partial_count = sum(
            1
            for item in results
            if item.get("research_status") == "Partial"
        )

        failed_count = sum(
            1
            for item in results
            if item.get("research_status") == "Failed"
        )

        needs_research_count = sum(
            1
            for item in results
            if item.get("research_status") == "Needs Research"
        )

        insufficient_data_count = sum(
            1
            for item in results
            if item.get("research_status") == "Insufficient Data"
        )

        contacts_saved_count = sum(
            item.get("contacts_saved", 0)
            for item in results
        )

        # ==========================================
        # STEP 8: RETURN EXECUTION SUMMARY
        # ==========================================

        return {

            "agent_name": self.AGENT_NAME,

            "total_companies_selected": len(companies),

            "completed": completed_count,

            "partial": partial_count,

            "failed": failed_count,

            "needs_research": needs_research_count,

            "insufficient_data": insufficient_data_count,

            "contacts_saved": contacts_saved_count,

            "results": results,

            "important_note": (
                "Website-extracted contact details are unverified. "
                "No outreach is performed by this agent."
            )
        }



# Reusable instance for API routes.

lead_enrichment_agent = LeadEnrichmentAgent()
