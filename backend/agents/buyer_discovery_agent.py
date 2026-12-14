import os
import json
import re
import time
import urllib.parse
import urllib.request
import urllib.error
import email.utils

from datetime import datetime, timezone

from sqlalchemy.orm import Session

from backend.models.models import Company, Lead, Product


class BuyerDiscoveryAgent:

    NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"

    OVERPASS_ENDPOINTS = [
        "https://ovp.dresel.systems/api-as/interpreter",
        "https://overpass-api.de/api/interpreter",
        "https://overpass.kumi.systems/api/interpreter"
    ]

    # USER_AGENT = "AISteelSalesAutomation/1.0"
    USER_AGENT = (
    "AISteelSalesAutomation/1.0 "
    "(contact: pravinw.ek@gmail.com)"
)
        # GOOGLE PROGRAMMABLE SEARCH


    LOCATION_CACHE = {}
    LAST_NOMINATIM_REQUEST = 0

    # =====================================================
    # PRODUCT TO INDUSTRY MAPPING
    # =====================================================

    PRODUCT_INDUSTRY_MAPPING = {
        "mild steel": [
            "metal processing",
            "metal fabrication",
            "steel fabrication",
            "automotive manufacturing",
            "machinery manufacturing"
        ],
        "alloy steel": [
            "automotive manufacturing",
            "automobile components",
            "forging",
            "foundry",
            "machinery manufacturing"
        ],
        "stainless steel": [
            "metal fabrication",
            "metal processing",
            "industrial equipment manufacturing"
        ],
        "bright steel": [
            "automotive components",
            "auto parts manufacturing",
            "precision machining",
            "machinery manufacturing"
        ],
        "carbon steel": [
            "metal processing",
            "metal fabrication",
            "steel fabrication",
            "machinery manufacturing"
        ],
        "steel tubes": [
            "automotive components",
            "auto parts manufacturing",
            "metal fabrication",
            "industrial equipment manufacturing"
        ],
        "forged components": [
            "automotive components",
            "forging",
            "machinery manufacturing"
        ],
        "automobile components": [
            "automotive manufacturing",
            "automobile components",
            "auto parts manufacturing",
            "vehicle parts manufacturing"
        ],
        "steel sheets": [
            "steel processing",
            "metal fabrication",
            "sheet metal fabrication"
        ],
        "steel pipes": [
            "steel processing",
            "pipe manufacturing",
            "industrial equipment manufacturing"
        ],
        "precision machined": [
            "precision machining",
            "automotive components",
            "machinery manufacturing"
        ]
    }

    INDUSTRY_KEYWORDS = [
        "steel manufacturing",
        "steel processing",
        "steel production",
        "steelmaking",
        "steel fabrication",
        "metal processing",
        "metalworking",
        "metal fabrication",
        "metal works",
        "iron works",
        "iron foundry",
        "foundry",
        "casting",
        "forging",
        "automotive manufacturing",
        "automobile manufacturing",
        "automotive components",
        "automobile components",
        "auto parts",
        "vehicle parts",
        "machinery manufacturing",
        "industrial machinery",
        "machine manufacturing",
        "precision machining",
        "cnc machining",
        "industrial equipment manufacturing",
        "engineering components",
        "sheet metal",
        "pipe manufacturing",
        "metal products",
        "steel products"
    ]

    # =====================================================
    # EXCLUDED OSM CATEGORIES
    # =====================================================

    EXCLUDED_TAG_VALUES = {
        "industrial": {
            "depot",
            "bus depot",
            "railway depot",
            "transport",
            "parking"
        },
        "industry": {
            "depot",
            "bus depot",
            "railway",
            "public transport",
            "transport",
            "parking"
        },
        "amenity": {
            "restaurant",
            "school",
            "college",
            "hospital",
            "parking",
            "bus station"
        },
        "office": {
            "travel agent"
        },
        "shop": {
            "supermarket",
            "convenience",
            "clothes",
            "beauty",
            "hairdresser",
            "jewelry",
            "watches",
            "books",
            "florist",
            "gift",
            "toys",
            "hardware",
            "tools",
            "car parts",
            "vehicle parts"
        },
        "craft": {
            "photographer",
            "tailor",
            "painter",
            "handicraft",
            "watchmaker",
            "electrician",
            "cleaning",
            "caterer",
            "key cutter"
        }
    }

    INDUSTRIAL_CATEGORIES = {
        "factory",
        "metalworking",
        "metal",
        "manufacturing",
        "steel",
        "foundry",
        "forging",
        "machine",
        "machinery",
        "industrial",
        "industrial plant",
        "industrial facility",
        "metal processing",
        "metal fabrication"
    }
    FABRICATION_CRAFTS = {
        "metal construction",
        "metalworking",
        "welder",
        "blacksmith"
    }

    # =====================================================
    # TEXT HELPERS
    # =====================================================

    @staticmethod
    def normalize_text(value):

        if value is None:
            return ""

        value = str(value).lower().strip()
        value = re.sub(r"[_\-]+", " ", value)
        value = re.sub(r"\s+", " ", value)

        return value

    @staticmethod
    def contains_phrase(text, phrase):

        text = BuyerDiscoveryAgent.normalize_text(text)
        phrase = BuyerDiscoveryAgent.normalize_text(phrase)

        if not text or not phrase:
            return False

        pattern = (
            r"(?<!\w)"
            + re.escape(phrase)
            + r"(?!\w)"
        )

        return bool(re.search(pattern, text))

    # =====================================================
    # HTTP REQUEST
    # =====================================================


    def make_request(
        self,
        url,
        data=None,
        timeout=70,
        max_retries=0
    ):

        headers = {
            "User-Agent": self.USER_AGENT,
            "Accept": "application/json"
        }

        retryable_status_codes = {
            429, 502, 503, 504
        }

        for attempt in range(max_retries + 1):

            request = urllib.request.Request(
                url,
                data=data,
                headers=headers
            )

            print(
                "\n[BUYER DISCOVERY] Request:",
                url if len(url) < 200 else url[:200] + "..."
            )

            try:

                with urllib.request.urlopen(
                    request,
                    timeout=timeout
                ) as response:

                    response_data = response.read()

                    if response.status != 200:
                        raise RuntimeError(
                            f"Unexpected HTTP status: {response.status}"
                        )

                if not response_data:
                    raise RuntimeError("Empty API response.")

                try:

                    result = json.loads(
                        response_data.decode("utf-8")
                    )

                except (json.JSONDecodeError, UnicodeDecodeError) as error:

                    preview = response_data[:300].decode(
                        "utf-8",
                        errors="replace"
                    )

                    raise RuntimeError(
                        f"Invalid JSON response: {preview}"
                    ) from error

                return result

            except urllib.error.HTTPError as error:

                status_code = error.code

                body = error.read().decode(
                    "utf-8",
                    errors="replace"
                )

                if (
                    status_code not in retryable_status_codes
                    or attempt >= max_retries
                ):

                    raise RuntimeError(
                        f"HTTP {status_code}: {body[:500]}"
                    ) from error

                # Read Retry-After header if available.
                retry_after = error.headers.get("Retry-After")

                wait_seconds = None

                if retry_after:

                    try:
                        wait_seconds = int(retry_after)

                    except ValueError:

                        try:
                            retry_date = (
                                email.utils.parsedate_to_datetime(
                                    retry_after
                                )
                            )

                            wait_seconds = max(
                                0,
                                int(
                                    (
                                        retry_date
                                        - datetime.now(timezone.utc)
                                    ).total_seconds()
                                )
                            )

                        except (TypeError, ValueError, OverflowError):
                            wait_seconds = None

                # Fallback backoff.
                if wait_seconds is None:

                    if status_code == 429:
                        wait_seconds = 30 * (2 ** attempt)
                    else:
                        wait_seconds = 5 * (2 ** attempt)

                # Avoid keeping an API task blocked for too long.
                if wait_seconds > 120:

                    raise RuntimeError(
                        f"HTTP {status_code}: Retry-After is "
                        f"{wait_seconds} seconds. Retry postponed."
                    ) from error

                print(
                    f"[BUYER DISCOVERY] HTTP {status_code}. "
                    f"Retrying after {wait_seconds} seconds. "
                    f"Attempt {attempt + 1}/{max_retries}"
                )

                time.sleep(wait_seconds)

        raise RuntimeError("API request failed after retries.")

    # =====================================================
    # ACTIVE PRODUCTS
    # =====================================================

    def get_active_products(self, db: Session):

        products = db.query(Product).filter(
            Product.is_active.is_(True)
        ).all()

        if not products:
            raise ValueError(
                "No active products found in Product Catalog."
            )

        return products

    # =====================================================
    # TARGET INDUSTRIES
    # =====================================================

    def get_target_industries(self, products):

        target_industries = set()

        for product in products:

            category = self.normalize_text(
                product.product_category
            )

            product_name = self.normalize_text(
                product.product_name
            )

            combined = f"{category} {product_name}"

            for key, industries in self.PRODUCT_INDUSTRY_MAPPING.items():

                if self.contains_phrase(combined, key):
                    target_industries.update(industries)

        if not target_industries:

            target_industries.update([
                "metal processing",
                "metal fabrication",
                "steel fabrication",
                "automotive components",
                "machinery manufacturing",
                "foundry",
                "forging",
                "precision machining"
            ])

        return sorted(target_industries)

    # =====================================================
    # LOCATION SEARCH
    # =====================================================


    def find_location(self, location):

        cache_key = self.normalize_text(location)

        if cache_key in self.LOCATION_CACHE:
            print("[LOCATION CACHE] Using cached location:", location)
            return self.LOCATION_CACHE[cache_key]
        
        # Special handling for Talegaon MIDC
        if "talegaon" in location.lower() and "midc" in location.lower():

            location_data = {
                "latitude": 18.7800,
                "longitude": 73.6920,
                "display_name": "Talegaon MIDC, Navlakh Umbre, Maval, Pune, Maharashtra, India"
            }

            self.LOCATION_CACHE[cache_key] = location_data

            print("\n[LOCATION SEARCH] Talegaon MIDC coordinates selected")
            print("Resolved Location:", location_data["display_name"])
            print("Latitude:", location_data["latitude"])
            print("Longitude:", location_data["longitude"])

            return location_data

        # -------------------------------------------------
        # STEP 1: PREPARE SEARCH QUERIES
        # -------------------------------------------------

        search_queries = []

        is_chakan = (
            "chakan" in location.lower()
            and "midc" in location.lower()
        )

        is_talegaon = "talegaon" in location.lower()

        if is_chakan:

            # Preserve previously working Chakan search.
            search_queries.append({
                "query": "Chakan, Khed, Pune, Maharashtra, India",
                "feature_type": "settlement"
            })

        elif is_talegaon:

            # First try the requested location without MIDC restriction.
            search_queries.extend([
                {
                    "query": location,
                    "feature_type": None
                },
                {
                    "query": "Talegaon Dabhade, Pune, Maharashtra, India",
                    "feature_type": None
                },
                {
                    "query": "Talegaon, Pune, Maharashtra, India",
                    "feature_type": None
                }
            ])

        else:

            search_queries.append({
                "query": location,
                "feature_type": None
            })

        # -------------------------------------------------
        # STEP 2: REMOVE DUPLICATE QUERIES
        # -------------------------------------------------

        unique_queries = []
        seen_queries = set()

        for item in search_queries:

            query_key = self.normalize_text(item["query"])

            if query_key not in seen_queries:

                seen_queries.add(query_key)
                unique_queries.append(item)

        # -------------------------------------------------
        # STEP 3: TRY NOMINATIM QUERIES
        # -------------------------------------------------

        for search_item in unique_queries:

            search_location = search_item["query"]

            # Respect Nominatim's request rate limit.
            elapsed = (
                time.monotonic()
                - BuyerDiscoveryAgent.LAST_NOMINATIM_REQUEST
            )

            if elapsed < 1.1:
                time.sleep(1.1 - elapsed)

            params_data = {
                "q": search_location,
                "format": "jsonv2",
                "limit": 10,
                "addressdetails": 1,
                "countrycodes": "in"
            }

            # Preserve Chakan's previous settlement search.
            if search_item["feature_type"]:
                params_data["featureType"] = (
                    search_item["feature_type"]
                )

            params = urllib.parse.urlencode(params_data)

            url = f"{self.NOMINATIM_URL}?{params}"

            print(
                "\n[LOCATION SEARCH] Trying:",
                search_location
            )

            try:

                results = self.make_request(
                    url,
                    timeout=30
                )

            finally:

                BuyerDiscoveryAgent.LAST_NOMINATIM_REQUEST = (
                    time.monotonic()
                )

            print("\n========== NOMINATIM LOCATION RESULTS ==========")
            print("Requested Location:", location)
            print("Search Query:", search_location)

            if isinstance(results, list):

                for index, item in enumerate(results):

                    print(f"\n[LOCATION RESULT {index + 1}]")
                    print("Display Name:", item.get("display_name"))
                    print("Latitude:", item.get("lat"))
                    print("Longitude:", item.get("lon"))
                    print("Type:", item.get("type"))
                    print("Class:", item.get("class"))

            else:

                print("Invalid Nominatim response:", results)

            print("================================================\n")

            # -------------------------------------------------
            # STEP 4: VALIDATE LOCATION RESULT
            # -------------------------------------------------

            if not isinstance(results, list) or not results:

                print(
                    "[LOCATION SEARCH] No results for:",
                    search_location
                )

                continue

            selected_location = None

            for item in results:

                try:

                    latitude = float(item["lat"])
                    longitude = float(item["lon"])

                    selected_location = {
                        "latitude": latitude,
                        "longitude": longitude,
                        "display_name": item.get("display_name")
                    }

                    break

                except (KeyError, TypeError, ValueError):

                    continue

            if not selected_location:

                print(
                    "[LOCATION SEARCH] No valid coordinates:",
                    search_location
                )

                continue

            # -------------------------------------------------
            # STEP 5: SAVE CACHE AND RETURN
            # -------------------------------------------------

            self.LOCATION_CACHE[cache_key] = selected_location

            print("\n[LOCATION SEARCH] Location resolved successfully.")
            print("Matched Query:", search_location)
            print("Resolved Location:", selected_location["display_name"])
            print("Latitude:", selected_location["latitude"])
            print("Longitude:", selected_location["longitude"])

            return selected_location

        # -------------------------------------------------
        # STEP 6: ALL SEARCH QUERIES FAILED
        # -------------------------------------------------

        raise ValueError(
            f"Location not found after fallback searches: {location}"
        )

    # =====================================================
    # OVERPASS QUERY
    # =====================================================

    def build_overpass_query(
        self,
        latitude,
        longitude,
        radius_km
    ):

        radius_meters = int(radius_km * 1000)

        return f"""
        [out:json][timeout:60];

        (
            nwr(around:{radius_meters},{latitude},{longitude})
                ["name"]["industrial"];

            nwr(around:{radius_meters},{latitude},{longitude})
                ["name"]["industry"];

            nwr(around:{radius_meters},{latitude},{longitude})
                ["name"]
                ["craft"~"^(metal_construction|welder|metalworking|blacksmith)$",i];

            nwr(around:{radius_meters},{latitude},{longitude})
                ["name"]["man_made"="works"];

            nwr(around:{radius_meters},{latitude},{longitude})
                ["name"]
                ["shop"~"^(metal|machinery)$",i];
        );

        out center tags;
        """

    # =====================================================
    # COMPANY DISCOVERY
    # =====================================================


    def discover_companies(
        self,
        latitude,
        longitude,
        radius_km
    ):
        query = self.build_overpass_query(
            latitude,
            longitude,
            radius_km
        )

        data = urllib.parse.urlencode({
            "data": query
        }).encode("utf-8")

        endpoint_errors = []
        valid_empty_endpoints = []

        for endpoint in self.OVERPASS_ENDPOINTS:

            print("\n[BUYER DISCOVERY] Trying:", endpoint)

            for attempt in range(1, 3):

                try:

                    result = self.make_request(
                        endpoint,
                        data=data,
                        timeout=70
                    )

                    if not isinstance(result, dict):
                        raise RuntimeError(
                            "Invalid Overpass response format."
                        )

                    if result.get("remark"):
                        raise RuntimeError(
                            f"Overpass query error: {result['remark']}"
                        )

                    elements = result.get("elements")

                    if not isinstance(elements, list):
                        raise RuntimeError(
                            "Invalid Overpass elements field."
                        )

                    valid_elements = [
                        element
                        for element in elements
                        if isinstance(element, dict)
                    ]

                    # Valid empty response: try next endpoint.

                    if not valid_elements:

                        print(
                            "[BUYER DISCOVERY] Valid zero-result response "
                            "from:",
                            endpoint
                        )

                        valid_empty_endpoints.append(endpoint)

                        break

                    print(
                        "[BUYER DISCOVERY] Elements received:",
                        len(valid_elements)
                    )

                    print(
                        "[BUYER DISCOVERY] Successful endpoint:",
                        endpoint
                    )

                    return valid_elements

                except Exception as error:

                    message = str(error)

                    print(
                        "[BUYER DISCOVERY] Endpoint error:",
                        message
                    )

                    endpoint_errors.append(
                        f"{endpoint}, attempt {attempt}: {message}"
                    )

                    if attempt == 1:

                        print(
                            "[BUYER DISCOVERY] Retrying endpoint..."
                        )

                        time.sleep(5)

        # All endpoints returned valid empty results.

        if valid_empty_endpoints:

            print(
                "[BUYER DISCOVERY] Endpoints with valid empty results:",
                len(valid_empty_endpoints)
            )

        if len(valid_empty_endpoints) == len(self.OVERPASS_ENDPOINTS):

            print(
                "[BUYER DISCOVERY] No companies found "
                "from any Overpass endpoint."
            )

            return []

        # Some endpoints returned empty results while others failed.

        if valid_empty_endpoints and endpoint_errors:

            raise RuntimeError(
                "Overpass discovery was incomplete. "
                "Some endpoints returned empty results while "
                "others failed. Errors: "
                + " | ".join(endpoint_errors)
            )

        raise RuntimeError(
            "All Overpass endpoints failed. "
            + " | ".join(endpoint_errors)
        )



    def discover_wikidata_companies(
        self,
        latitude,
        longitude,
        radius_km
    ):
        """
        Discover geographically located company entities
        having Wikidata industry evidence.

        These are discovery candidates, not verified buyers.
        """

        endpoint = "https://query.wikidata.org/sparql"

        sparql_query = f"""
        SELECT DISTINCT
            ?company
            ?companyLabel
            ?industryLabel
            ?website
            ?countryLabel
            ?locationLabel
            ?distance
        WHERE {{

            SERVICE wikibase:around {{
                ?company wdt:P625 ?coordinates .

                bd:serviceParam wikibase:center
                    "Point({longitude} {latitude})"^^geo:wktLiteral ;

                    wikibase:radius "{radius_km}" ;

                    wikibase:distance ?distance .
            }}

            ?company wdt:P31/wdt:P279* wd:Q783794 .

            ?company wdt:P452 ?industry .

            ?industry rdfs:label ?industryLabel .
            FILTER(LANG(?industryLabel) = "en")

            ?company rdfs:label ?companyLabel .
            FILTER(LANG(?companyLabel) = "en")

            OPTIONAL {{
                ?company wdt:P856 ?website .
            }}

            OPTIONAL {{
                ?company wdt:P17 ?country .
                ?country rdfs:label ?countryLabel .
                FILTER(LANG(?countryLabel) = "en")
            }}

            OPTIONAL {{
                ?company wdt:P131 ?location .
                ?location rdfs:label ?locationLabel .
                FILTER(LANG(?locationLabel) = "en")
            }}
        }}
        ORDER BY ?distance
        LIMIT 500
        """

        params = urllib.parse.urlencode({
            "query": sparql_query,
            "format": "json"
        })

        # url = endpoint + "?" + params

        # print("\n[BUYER DISCOVERY] Querying Wikidata...")

        # result = self.make_request(
        #     url,
        #     timeout=70
        # )
        params = urllib.parse.urlencode({
            "query": sparql_query
        }).encode("utf-8")

        result = self.make_request(
            endpoint,
            data=params,
            timeout=70
        )

        if not isinstance(result, dict):
            raise RuntimeError("Invalid Wikidata response.")

        bindings = (
            result.get("results", {})
            .get("bindings", [])
        )

        if not isinstance(bindings, list):
            raise RuntimeError("Invalid Wikidata results format.")

        # Aggregate multiple rows belonging to the same QID.
        company_records = {}

        for item in bindings:

            company_uri = (
                item.get("company", {})
                .get("value", "")
                .strip()
            )

            company_name = (
                item.get("companyLabel", {})
                .get("value", "")
                .strip()
            )

            if not company_uri or not company_name:
                continue

            qid = company_uri.rstrip("/").rsplit("/", 1)[-1]

            if not qid:
                continue

            if qid not in company_records:
                company_records[qid] = {
                    "company_name": company_name,
                    "industries": set(),
                    "websites": set(),
                    "countries": set(),
                    "locations": set()
                }

            industry = (
                item.get("industryLabel", {})
                .get("value", "")
                .strip()
            )

            website = (
                item.get("website", {})
                .get("value", "")
                .strip()
            )

            country = (
                item.get("countryLabel", {})
                .get("value", "")
                .strip()
            )

            location_name = (
                item.get("locationLabel", {})
                .get("value", "")
                .strip()
            )

            if industry:
                company_records[qid]["industries"].add(industry)

            if website:
                company_records[qid]["websites"].add(website)

            if country:
                company_records[qid]["countries"].add(country)

            if location_name:
                company_records[qid]["locations"].add(location_name)

        discovered = []

        for qid, record in company_records.items():

            industries = sorted(record["industries"])
            websites = sorted(record["websites"])
            countries = sorted(record["countries"])
            locations = sorted(record["locations"])

            # Industry evidence is kept separate from location evidence.
            industry_text = "; ".join(industries)

            tags = {
                "name": record["company_name"],
                "industry": industry_text,
                "description": (
                    "Wikidata industry: " + industry_text
                    if industry_text else ""
                ),
                "website": websites[0] if websites else "",
                "addr:country": countries[0] if countries else "",
                "wikidata:locations": "; ".join(locations)
            }

            discovered.append({
                "_wikidata_result": True,
                "_source": "Wikidata",
                "id": qid,
                "type": "wikidata",
                "tags": tags
            })

        print(
            "[BUYER DISCOVERY] Wikidata unique companies:",
            len(discovered)
        )

        return discovered


    # =====================================================
    # COMBINED FREE DISCOVERY
    # =====================================================

    def discover_all_companies(
        self,
        latitude,
        longitude,
        radius_km,
        location,
        target_industries
    ):
        """
        Combined discovery using:
        1. OpenStreetMap
        2. Wikidata

        All records require independent research.
        """

        source_status = {
            "openstreetmap": "pending",
            "google_search": "disabled",
            "wikidata": "pending"
        }

        all_companies = []

        # STEP 1: OpenStreetMap

        try:

            osm_results = self.discover_companies(
                latitude,
                longitude,
                radius_km
            )

            valid_osm_results = [
                element
                for element in osm_results
                if isinstance(element, dict)
            ]

            all_companies.extend(valid_osm_results)

            source_status["openstreetmap"] = "success"

            print(
                "[BUYER DISCOVERY] OSM candidates:",
                len(valid_osm_results)
            )

        except Exception as error:

            source_status["openstreetmap"] = "failed"

            print(
                "[BUYER DISCOVERY] OSM error:",
                str(error)
            )

        # STEP 2: Wikidata

        try:

            wikidata_results = self.discover_wikidata_companies(
                latitude,
                longitude,
                radius_km
            )

            valid_wikidata_results = [
                element
                for element in wikidata_results
                if isinstance(element, dict)
            ]

            all_companies.extend(valid_wikidata_results)

            source_status["wikidata"] = "success"

            print(
                "[BUYER DISCOVERY] Wikidata candidates:",
                len(valid_wikidata_results)
            )

        except Exception as error:

            source_status["wikidata"] = "failed"

            print(
                "[BUYER DISCOVERY] Wikidata error:",
                str(error)
            )

        # STEP 3: Final source summary

        if (
            source_status["openstreetmap"] == "failed"
            and source_status["wikidata"] == "failed"
        ):

            raise RuntimeError(
                "All company discovery sources failed."
            )

        print(
            "[BUYER DISCOVERY] Combined candidates:",
            len(all_companies)
        )

        print(
            "[BUYER DISCOVERY] Source status:",
            source_status
        )

        return all_companies, source_status


    # =====================================================
    # EXTRACT COMPANY
    # =====================================================


    def extract_company(self, element):

        # GOOGLE SEARCH RESULT

        if element.get("_google_result"):

            title = str(element.get("title") or "").strip()

            company_name = re.split(
                r"\s+[|–—]\s+",
                title,
                maxsplit=1
            )[0].strip()

            if not company_name:
                return None

            return {
                "name": company_name,
                "company_name": company_name,
                "industry": "",
                "description": element.get("snippet", ""),
                "product": "",
                "business_type": "Needs Research",
                "address": "",
                "city": "",
                "state": "",
                "country": "India",
                "website": element.get("link", ""),
                "source": "Google Search",
                "osm_id": None,
                "osm_type": None,
                "search_query": element.get("search_query", ""),
                "tags": {}
            }

        # OPENSTREETMAP / WIKIDATA RESULT

        tags = element.get("tags") or {}
        source = element.get("_source") or "OpenStreetMap"

        if not isinstance(tags, dict):
            return None

        # 1. Filter obvious area-only records

        landuse_value = str(
            tags.get("landuse") or ""
        ).strip().lower()

        industrial_value = str(
            tags.get("industrial") or ""
        ).strip().lower()

        has_business_identity = any([
            tags.get("industry"),
            tags.get("manufacturer"),
            tags.get("product"),
            tags.get("website"),
            tags.get("contact:website")
        ])

        if (
            landuse_value in {
                "industrial",
                "commercial",
                "residential"
            }
            and not has_business_identity
            and not tags.get("name")
        ):
            return None

        # Factory tag alone does not establish a company identity

        if (
            industrial_value == "factory"
            and not has_business_identity
        ):
            return None

        # 2. Company name with English fallback

        name = (
            tags.get("name")
            or tags.get("name:en")
            or tags.get("official_name")
            or tags.get("short_name")
            or ""
        )

        name = str(name).strip()

        if not name:
            return None

        # 3. Industry

        industry = (
            tags.get("industry")
            or tags.get("industry:en")
            or ""
        )

        # 4. Description

        description = (
            tags.get("description")
            or tags.get("description:en")
            or tags.get("short_description")
            or ""
        )

        # 5. Products

        product = (
            tags.get("product")
            or tags.get("product:en")
            or tags.get("manufacturer")
            or ""
        )

        # 6. Address

        address_parts = [
            tags.get("addr:housenumber"),
            tags.get("addr:street"),
            tags.get("addr:suburb"),
            tags.get("addr:city"),
            tags.get("addr:postcode")
        ]

        address = ", ".join(
            str(part).strip()
            for part in address_parts
            if part and str(part).strip()
        )

        city = (
            tags.get("addr:city")
            or tags.get("addr:town")
            or tags.get("addr:village")
            or tags.get("addr:suburb")
            or ""
        )

        # 7. Website

        website = (
            tags.get("website")
            or tags.get("contact:website")
            or tags.get("url")
            or ""
        )

        # 8. Final extracted company data

        return {
            "name": name,
            "company_name": name,
            "industry": industry,
            "description": description,
            "product": product,
            "business_type": self.classify_business(tags),
            "address": address,
            "city": city,
            "state": tags.get("addr:state") or "",
            "country": tags.get("addr:country") or "",
            "website": website,
            "source": source,
            "osm_id": element.get("id"),
            "osm_type": element.get("type"),
            "search_query": element.get("search_query", ""),
            "tags": tags
        }


    # =====================================================
    # BUSINESS CLASSIFICATION
    # =====================================================


    def classify_business(self, tags):

        if not isinstance(tags, dict):
            return "Unknown"

        # =========================================
        # STEP 1: NORMALIZE TAGS
        # =========================================

        industrial = self.normalize_text(
            tags.get("industrial")
        )

        industry = self.normalize_text(
            tags.get("industry")
        )

        craft = self.normalize_text(
            tags.get("craft")
        )

        shop = self.normalize_text(
            tags.get("shop")
        )

        man_made = self.normalize_text(
            tags.get("man_made")
        )

        # =========================================
        # STEP 2: PREPARE BUSINESS TEXT
        # =========================================

        business_text = " ".join([
            industry,
            industrial,
            craft,
            self.normalize_text(tags.get("product")),
            self.normalize_text(tags.get("product:en")),
            self.normalize_text(tags.get("description")),
            self.normalize_text(tags.get("description:en")),
            self.normalize_text(tags.get("short_description")),
            self.normalize_text(tags.get("manufacturer"))
        ])

        # =========================================
        # STEP 3: MANUFACTURER KEYWORDS
        # =========================================

        manufacturer_keywords = [
            "steel manufacturing",
            "steel production",
            "steelmaking",
            "metal manufacturing",
            "metal processing",
            "machine manufacturing",
            "machinery manufacturing",
            "automotive manufacturing",
            "automobile manufacturing",
            "automotive components manufacturing",
            "automobile components manufacturing",
            "foundry",
            "casting",
            "forging",
            "industrial equipment manufacturing",
            "pipe manufacturing",
            "precision machining",
            "cnc machining"
        ]

        # =========================================
        # STEP 4: FABRICATOR KEYWORDS
        # =========================================

        fabricator_keywords = [
            "metal fabrication",
            "steel fabrication",
            "metal construction",
            "sheet metal fabrication",
            "metalworking",
            "welder",
            "blacksmith"
        ]

        # =========================================
        # STEP 5: DISTRIBUTOR KEYWORDS
        # =========================================

        distributor_keywords = [
            "wholesale",
            "wholesaler",
            "distributor",
            "distribution"
        ]

        # =========================================
        # STEP 6: STOCKIST KEYWORDS
        # =========================================

        stockist_keywords = [
            "metal stockist",
            "steel stockist",
            "steel supplier",
            "metal supplier"
        ]

        # =========================================
        # STEP 7: MANUFACTURER CHECK
        # =========================================

        if any(
            self.contains_phrase(business_text, word)
            for word in manufacturer_keywords
        ):
            return "Manufacturer"

        # =========================================
        # STEP 8: FABRICATOR CHECK
        # =========================================

        fabrication_crafts = {
            self.normalize_text(value)
            for value in self.FABRICATION_CRAFTS
        }

        if (
            craft in fabrication_crafts
            or any(
                self.contains_phrase(business_text, word)
                for word in fabricator_keywords
            )
        ):
            return "Fabricator"

        # =========================================
        # STEP 9: STOCKIST CHECK
        # =========================================

        if any(
            self.contains_phrase(business_text, word)
            for word in stockist_keywords
        ):
            return "Stockist"

        # =========================================
        # STEP 10: DISTRIBUTOR CHECK
        # =========================================

        if any(
            self.contains_phrase(business_text, word)
            for word in distributor_keywords
        ):
            return "Distributor"

        # =========================================
        # STEP 11: NEEDS RESEARCH
        # =========================================

        industrial_categories = {
            self.normalize_text(value)
            for value in self.INDUSTRIAL_CATEGORIES
        }

        if (
            industrial in industrial_categories
            or industry
            or craft
            or man_made == "works"
            or shop in {"metal", "machinery"}
        ):
            return "Needs Research"

        # =========================================
        # STEP 12: UNKNOWN
        # =========================================

        return "Unknown"


    # =====================================================
    # EXCLUSION CHECK
    # =====================================================

    def get_exclusion_reason(self, tags):

        for tag_key, excluded_values in self.EXCLUDED_TAG_VALUES.items():

            tag_value = self.normalize_text(
                tags.get(tag_key)
            )

            normalized_exclusions = {
                self.normalize_text(value)
                for value in excluded_values
            }

            if tag_value and tag_value in normalized_exclusions:

                return (
                    f"Excluded OSM category: "
                    f"{tag_key}={tag_value}"
                )

        return None

    # =====================================================
    # COMPANY RELEVANCE
    # =====================================================


    def check_company_relevance(self, company, target_industries):

        tags = company.get("tags") or {}

        company_name = (
            company.get("company_name")
            or company.get("name")
            or ""
        )

        industry = company.get("industry") or ""

        description = (
            company.get("description")
            or company.get("company_description")
            or ""
        )

        product = company.get("product") or ""

        result = {
            "is_relevant": False,
            "classification": "Irrelevant",
            "business_type": "Needs Research",
            "reason": "",
            "matching_terms": [],
            "industry_matches": [],
            "description_matches": []
        }

        # 1. Exclude clearly unrelated categories

        exclusion_reason = self.get_exclusion_reason(tags)

        if exclusion_reason:
            result["reason"] = exclusion_reason
            return result

        # 2. Prepare searchable industry text

        industry_text = " ".join([
            self.normalize_text(industry),
            self.normalize_text(tags.get("industry")),
            self.normalize_text(tags.get("industry:en"))
        ])

        # 3. Prepare searchable description and product text

        description_text = " ".join([
            self.normalize_text(description),
            self.normalize_text(tags.get("description")),
            self.normalize_text(tags.get("description:en")),
            self.normalize_text(tags.get("short_description")),
            self.normalize_text(product),
            self.normalize_text(tags.get("product")),
            self.normalize_text(tags.get("product:en")),
            self.normalize_text(tags.get("manufacturer"))
        ])

        # 4. Match target industries and keywords

        keywords = set(target_industries or [])
        keywords.update(self.INDUSTRY_KEYWORDS)

        industry_matches = []
        description_matches = []

        for keyword in keywords:

            if not keyword:
                continue

            normalized_keyword = self.normalize_text(keyword)

            if not normalized_keyword:
                continue

            if self.contains_phrase(
                industry_text,
                normalized_keyword
            ):
                industry_matches.append(normalized_keyword)

            if self.contains_phrase(
                description_text,
                normalized_keyword
            ):
                description_matches.append(normalized_keyword)

        industry_matches = sorted(set(industry_matches))
        description_matches = sorted(set(description_matches))

        matching_terms = sorted(set(
            industry_matches + description_matches
        ))

        # 5. Read OSM industrial evidence

        industrial_value = self.normalize_text(
            tags.get("industrial")
        )

        industry_value = self.normalize_text(
            tags.get("industry")
        )

        craft_value = self.normalize_text(
            tags.get("craft")
        )

        man_made_value = self.normalize_text(
            tags.get("man_made")
        )

        shop_value = self.normalize_text(
            tags.get("shop")
        )

        landuse_value = self.normalize_text(
            tags.get("landuse")
        )

        industrial_categories = {
            self.normalize_text(value)
            for value in self.INDUSTRIAL_CATEGORIES
        }

        fabrication_crafts = {
            self.normalize_text(value)
            for value in self.FABRICATION_CRAFTS
        }

        industrial_evidence = (
            industrial_value in industrial_categories
            or industry_value in industrial_categories
        )

        fabrication_evidence = (
            craft_value in fabrication_crafts
        )

        works_evidence = (
            man_made_value == "works"
        )

        metal_business_evidence = (
            shop_value in {"metal", "machinery"}
        )

        # 6. Company name is weak evidence only

        name_keywords = [
            "steel",
            "foundry",
            "forging",
            "forge",
            "metal",
            "machinery",
            "machine tools",
            "automotive",
            "automobile",
            "engineering",
            "casting",
            "precision engineering"
        ]

        normalized_name = self.normalize_text(company_name)

        name_matches = [
            keyword
            for keyword in name_keywords
            if self.contains_phrase(
                normalized_name,
                keyword
            )
        ]

        name_evidence = bool(name_matches)

        # 7. Classify business

        business_type = self.classify_business(tags)

        # 8. Industrial area without business evidence

        if (
            landuse_value == "industrial"
            and not industry_matches
            and not description_matches
            and not industry_value
            and not tags.get("manufacturer")
            and not tags.get("product")
            and not tags.get("website")
            and not tags.get("contact:website")
        ):

            result.update({
                "business_type": "Needs Research",
                "reason": (
                    "Industrial land or area detected. "
                    "Company identity is not established."
                ),
                "matching_terms": matching_terms,
                "industry_matches": industry_matches,
                "description_matches": description_matches
            })

            return result

        # 9. Direct target-industry match

        if industry_matches or description_matches:

            reasons = []

            if industry_matches:
                reasons.append("Target industry matched")

            if description_matches:
                reasons.append(
                    "Target product or description matched"
                )

            return {
                "is_relevant": True,
                "classification": "Relevant",
                "business_type": business_type,
                "reason": (
                    "; ".join(reasons)
                    + ". Independent buyer research required."
                ),
                "matching_terms": matching_terms,
                "industry_matches": industry_matches,
                "description_matches": description_matches
            }

        # 10. Candidate evidence

        candidate_evidence = (
            industrial_evidence
            or fabrication_evidence
            or works_evidence
            or metal_business_evidence
            or name_evidence
        )

        if candidate_evidence:

            evidence = []

            if industrial_evidence:
                evidence.append("Industrial category")

            if fabrication_evidence:
                evidence.append("Fabrication activity")

            if works_evidence:
                evidence.append("Industrial works location")

            if metal_business_evidence:
                evidence.append(
                    "Metal or machinery business category"
                )

            if name_evidence:
                evidence.append(
                    "Industrial-related company name: "
                    + ", ".join(sorted(set(name_matches)))
                )

            return {
                "is_relevant": True,
                "classification": "Candidate",
                "business_type": (
                    business_type
                    if business_type not in {"Unknown", ""}
                    else "Needs Research"
                ),
                "reason": (
                    "Industrial candidate identified. Evidence: "
                    + "; ".join(evidence)
                    + ". Independent research required."
                ),
                "matching_terms": matching_terms,
                "industry_matches": industry_matches,
                "description_matches": description_matches
            }

        # 11. No sufficient evidence

        result.update({
            "business_type": business_type,
            "reason": (
                "No sufficient industrial or target-industry evidence."
            ),
            "matching_terms": matching_terms,
            "industry_matches": industry_matches,
            "description_matches": description_matches
        })

        return result


    # =====================================================
    # POTENTIAL SCORING
    # =====================================================


    def calculate_potential(self, company, target_industries):

        tags = company.get("tags") or {}

        if not isinstance(tags, dict):
            tags = {}

        # =========================================
        # STEP 1: PREPARE INDUSTRY TEXT
        # =========================================

        industry = " ".join([
            self.normalize_text(company.get("industry")),
            self.normalize_text(tags.get("industry")),
            self.normalize_text(tags.get("industry:en")),
            self.normalize_text(tags.get("industrial"))
        ])

        # =========================================
        # STEP 2: PREPARE DESCRIPTION TEXT
        # =========================================

        description = " ".join([
            self.normalize_text(company.get("description")),
            self.normalize_text(company.get("company_description")),
            self.normalize_text(company.get("product")),
            self.normalize_text(tags.get("description")),
            self.normalize_text(tags.get("description:en")),
            self.normalize_text(tags.get("short_description")),
            self.normalize_text(tags.get("product")),
            self.normalize_text(tags.get("product:en")),
            self.normalize_text(tags.get("manufacturer"))
        ])

        # =========================================
        # STEP 3: BUSINESS CLASSIFICATION
        # =========================================

        business_type = (
            company.get("business_type")
            or self.classify_business(tags)
            or "Needs Research"
        )

        # =========================================
        # STEP 4: TARGET INDUSTRY MATCHING
        # =========================================

        keywords = set(target_industries or [])
        keywords.update(self.INDUSTRY_KEYWORDS)

        normalized_keywords = sorted({
            self.normalize_text(keyword)
            for keyword in keywords
            if keyword and self.normalize_text(keyword)
        })

        industry_matches = [
            keyword
            for keyword in normalized_keywords
            if self.contains_phrase(industry, keyword)
        ]

        description_matches = [
            keyword
            for keyword in normalized_keywords
            if self.contains_phrase(description, keyword)
        ]

        industry_matches = sorted(set(industry_matches))
        description_matches = sorted(set(description_matches))

        # =========================================
        # STEP 5: INITIAL SCORE
        # =========================================

        score = 0
        reasons = []

        # Industry evidence

        if industry_matches:

            score += 45

            reasons.append(
                "Target industry evidence: +45"
            )

        # Product / description evidence

        if description_matches:

            score += 35

            reasons.append(
                "Target product or description evidence: +35"
            )

        # =========================================
        # STEP 6: BUSINESS TYPE SCORE
        # =========================================

        business_scores = {

            "Manufacturer": 15,

            "Fabricator": 12,

            "Distributor": 8,

            "Stockist": 8,

            "Needs Research": 0,

            "Unknown": 0

        }

        type_score = business_scores.get(
            business_type,
            0
        )

        # Business type points are awarded only
        # when direct target-industry evidence exists.

        if industry_matches or description_matches:

            score += type_score

            if type_score:

                reasons.append(
                    f"Business classification evidence: +{type_score}"
                )

        score = min(score, 95)

        # =========================================
        # STEP 7: EVIDENCE CONFIDENCE
        # =========================================

        if industry_matches and description_matches:

            confidence = 90

        elif industry_matches:

            confidence = 70

        elif description_matches:

            confidence = 60

        else:

            confidence = 20

        # =========================================
        # STEP 8: POTENTIAL LEVEL
        # =========================================

        if not industry_matches and not description_matches:

            potential = "Insufficient Data"

            reasons.append(
                "Direct target-industry evidence unavailable."
            )

        elif score >= 70:

            potential = "High"

        elif score >= 45:

            potential = "Medium"

        else:

            potential = "Low"

        # =========================================
        # STEP 9: FINAL RESEARCH QUALIFICATION
        # =========================================

        reasons.append(
            "Preliminary discovery assessment. "
            "Buyer intent, steel consumption, "
            "purchasing requirements and actual buying "
            "potential are not verified."
        )

        # =========================================
        # STEP 10: RETURN RESULT
        # =========================================

        return {

            "potential_level": potential,

            "potential_score": score,

            "potential_reason": "; ".join(reasons),

            "potential_confidence": confidence,

            "research_status": "Needs Research"

        }


    # =====================================================
    # DUPLICATE NORMALIZATION
    # =====================================================

    def normalize_company_name(self, name):

        name = self.normalize_text(name)

        # Convert punctuation into spaces
        name = re.sub(r"[^a-z0-9\s]", " ", name)

        # Normalize multiple spaces
        name = re.sub(r"\s+", " ", name).strip()

        # Remove legal entity suffixes from the end
        suffix_pattern = (
            r"\b(private limited|pvt limited|pvt ltd|"
            r"limited|ltd|llp|incorporated|inc)\s*$"
        )

        while re.search(suffix_pattern, name):
            name = re.sub(
                suffix_pattern,
                "",
                name
            ).strip()

        # Final normalized company name
        return re.sub(r"[^a-z0-9]", "", name)


    def is_generic_company_name(self, name):

        normalized = self.normalize_company_name(name)

        generic_names = {
            "company",
            "thecompany",
            "factory",
            "thefactory",
            "factoryunit",
            "industry",
            "industries",
            "industrialarea",
            "industrialestate",
            "industrialpark",
            "industrialzone",
            "industrialunit",
            "manufacturingunit",
            "workshop",
            "warehouse",
            "godown",
            "depot",
            "parking",
            "busdepot",
            "raildepot",
            "unit"
        }

        return normalized in generic_names


    def normalize_website(self, website):

        if not website:
            return ""

        website = str(website).lower().strip()

        website = re.sub(
            r"^https?://",
            "",
            website
        )

        website = website.split("/")[0]
        website = website.removeprefix("www.")

        return website.rstrip(".")

    # =====================================================
    # EXISTING DUPLICATES
    # =====================================================


    def get_existing_company_keys(self, db):

        rows = db.query(
            Company.company_name,
            Company.website
        ).all()

        existing_names = set()
        existing_websites = set()

        for row in rows:

            name = self.normalize_company_name(
                row.company_name
            )

            website = self.normalize_website(
                row.website
            )

            if name:
                existing_names.add(name)

            if website:
                existing_websites.add(website)

        print("\n========== EXISTING DATABASE KEYS ==========")
        print("Existing company names:", len(existing_names))
        print("Existing websites:", len(existing_websites))
        print("=============================================\n")

        return existing_names, existing_websites



    def company_exists(
        self,
        company_data,
        existing_names,
        existing_websites
    ):

        name = self.normalize_company_name(
            company_data.get("company_name")
        )

        website = self.normalize_website(
            company_data.get("website")
        )

        name_exists = (
            bool(name) and name in existing_names
        )

        website_exists = (
            bool(website) and website in existing_websites
        )

        if name_exists or website_exists:

            duplicate_reason = []

            if name_exists:
                duplicate_reason.append("Company name matched")

            if website_exists:
                duplicate_reason.append("Website matched")

            print("\n[DATABASE DUPLICATE]")
            print("Company:", company_data.get("company_name"))
            print("Normalized name:", name)
            print("Website:", website)
            print("Reason:", ", ".join(duplicate_reason))
            print("---------------------------------------------")

            return True

        print("\n[NEW DATABASE CANDIDATE]")
        print("Company:", company_data.get("company_name"))
        print("Normalized name:", name)
        print("Website:", website)

        return False


    # =====================================================
    # SAVE COMPANY AND LEAD
    # =====================================================

    def save_company(
        self,
        db,
        company_data,
        relevance_data,
        potential_data
    ):

        tags = company_data.get("tags") or {}

        description = company_data.get("description")

        if not description:

            evidence_parts = []

            for key in [
                "industrial",
                "industry",
                "craft",
                "shop",
                "product",
                "man_made"
            ]:

                if tags.get(key):
                    evidence_parts.append(
                        f"{key}: {tags[key]}"
                    )

            if evidence_parts:
                description = (
                    "OpenStreetMap evidence: "
                    + "; ".join(evidence_parts)
                )

        company = Company(

            company_name=company_data["company_name"],

            industry=company_data.get("industry") or None,

            company_type=relevance_data["business_type"],

            website=company_data.get("website") or None,

            country=company_data.get("country") or None,

            state=company_data.get("state") or None,

            city=company_data.get("city") or None,

            address=company_data.get("address") or None,

            # source="OpenStreetMap",
            source=company_data.get("source", "OpenStreetMap"),


            company_description=description,

            employee_count=None,

            annual_turnover=None,

            company_size=None,

            potential_level=potential_data["potential_level"],

            potential_score=potential_data["potential_score"],

            potential_reason=potential_data["potential_reason"],

            potential_confidence=potential_data[
                "potential_confidence"
            ],

            research_status=potential_data["research_status"],

            # research_source="OpenStreetMap",
            # research_source=company_data.get("source", "OpenStreetMap"),
            research_source=None,

            # Discovery is not independent research.
            researched_at=None
        )

        db.add(company)
        db.flush()

        lead = Lead(

            company_id=company.company_id,

            lead_source="Buyer Discovery Agent",

            lead_status="New Lead",

            priority=(
                "High"
                if potential_data["potential_level"] == "High"
                else "Medium"
            ),

            notes=(
                "Preliminary B2B company discovery completed. "
                f"Business Type: {relevance_data['business_type']}. "
                f"Classification: {relevance_data['classification']}. "
                f"Potential: {potential_data['potential_level']}. "
                f"Potential Score: {potential_data['potential_score']}. "
                "Research Status: Needs Research. "
                "Company identity, actual buying requirements, "
                "contact details and purchase intent must be verified "
                "before any outreach."
            )
        )

        db.add(lead)

        return company

    # =====================================================
    # MAIN EXECUTION
    # =====================================================


    def run(
        self,
        db: Session,
        location,
        radius_km=10
    ):

        # =====================================================
        # STEP 0: INPUT VALIDATION
        # =====================================================

        if not isinstance(location, str) or len(location.strip()) < 2:
            raise ValueError("A valid search location is required.")

        location = location.strip()

        try:
            radius_km = float(radius_km)
        except (TypeError, ValueError):
            raise ValueError("Radius must be a valid number.")

        if not 1 <= radius_km <= 50:
            raise ValueError("Radius must be between 1 and 50 KM.")

        # =====================================================
        # STEP 1: INITIALIZE VARIABLES
        # =====================================================

        # saved_companies = []

        # duplicate_count = 0
        # database_duplicates = 0
        # discovery_duplicates = 0

        # skipped_count = 0
        # irrelevant_records_filtered = 0
        # invalid_names_filtered = 0

        # filter_reasons = {}
        # rejected_samples = []

        # seen_names = set()
        # seen_websites = set()

        # =====================================================
        # STEP 1: INITIALIZE VARIABLES
        # =====================================================

        saved_companies = []

        companies_saved = 0

        duplicate_count = 0
        database_duplicates = 0
        discovery_duplicates = 0

        skipped_count = 0
        irrelevant_records_filtered = 0
        invalid_names_filtered = 0

        business_type_counts = {}
        potential_counts = {}

        filter_reasons = {}
        rejected_samples = []

        seen_names = set()
        seen_websites = set()

        # =====================================================
        # HELPER: UPDATE FILTER REASONS
        # =====================================================

        def add_filter_reason(reason):

            reason = reason or "Unknown filtering reason"

            filter_reasons[reason] = (
                filter_reasons.get(reason, 0) + 1
            )

        # =====================================================
        # HELPER: ADD REJECTED SAMPLE
        # =====================================================

        def add_rejected_sample(
            company_data,
            classification,
            reason
        ):

            if len(rejected_samples) >= 50:
                return

            rejected_samples.append({

                "company_name": (
                    company_data.get("company_name")
                    or company_data.get("name")
                    or ""
                ),

                "industry": company_data.get("industry", ""),

                "classification": classification,

                "reason": reason,

                "osm_tags": company_data.get("tags", {})

            })

        try:

            # =================================================
            # STEP 2: GET ACTIVE PRODUCTS
            # =================================================

            active_products = self.get_active_products(db)

            target_industries = self.get_target_industries(
                active_products
            )

            # =================================================
            # STEP 3: RESOLVE LOCATION
            # =================================================

            location_data = self.find_location(location)

            if not location_data:

                raise ValueError(
                    "Unable to resolve the requested location."
                )

            latitude = location_data["latitude"]
            longitude = location_data["longitude"]

            # =================================================
            # STEP 4: DISCOVER COMPANIES
            # =================================================

            discovered_elements, source_status = (
                self.discover_all_companies(
                    latitude,
                    longitude,
                    radius_km,
                    location,
                    target_industries
                )
            )

            if not isinstance(discovered_elements, list):

                raise RuntimeError(
                    "Discovery source returned an invalid result."
                )

            # =================================================
            # STEP 5: LOAD EXISTING DATABASE DUPLICATES
            # =================================================

            existing_names, existing_websites = (
                self.get_existing_company_keys(db)
            )

            # Normalize existing duplicate keys

            existing_names = {
                self.normalize_company_name(name)
                for name in existing_names
                if name
            }

            existing_websites = {
                self.normalize_website(website)
                for website in existing_websites
                if website
            }

            # =================================================
            # STEP 6: PROCESS DISCOVERED RECORDS
            # =================================================

            for element in discovered_elements:

                # ---------------------------------------------
                # 6.1 Extract company information
                # ---------------------------------------------

                company_data = self.extract_company(element)

                if not isinstance(company_data, dict) or not company_data:

                    skipped_count += 1
                    continue

                company_name = (
                    company_data.get("company_name")
                    or company_data.get("name")
                    or ""
                )

                if not isinstance(company_name, str) or not company_name.strip():

                    invalid_names_filtered += 1

                    add_filter_reason(
                        "Company name is missing or invalid"
                    )

                    continue

                company_name = company_name.strip()

                company_data["company_name"] = company_name
                company_data["name"] = company_name

                # ---------------------------------------------
                # 6.2 Normalize company name and website
                # ---------------------------------------------

                normalized_name = self.normalize_company_name(
                    company_name
                )

                normalized_website = self.normalize_website(
                    company_data.get("website")
                )

                if not normalized_name:

                    invalid_names_filtered += 1

                    add_filter_reason(
                        "Company name normalization failed"
                    )

                    continue

                # ---------------------------------------------
                # 6.3 Generic company name filtering
                # ---------------------------------------------

                if self.is_generic_company_name(company_name):

                    skipped_count += 1

                    reason = (
                        "Generic or non-identifying company name"
                    )

                    add_filter_reason(reason)

                    add_rejected_sample(
                        company_data,
                        "Generic Name",
                        reason
                    )

                    continue

                # ---------------------------------------------
                # 6.4 Relevance checking
                # ---------------------------------------------

                relevance_data = self.check_company_relevance(
                    company_data,
                    target_industries
                )

                if not isinstance(relevance_data, dict):

                    skipped_count += 1

                    add_filter_reason(
                        "Invalid relevance response"
                    )

                    continue

                if not relevance_data.get("is_relevant", False):

                    irrelevant_records_filtered += 1

                    reason = relevance_data.get(
                        "reason",
                        "Insufficient industrial evidence"
                    )

                    add_filter_reason(reason)

                    add_rejected_sample(
                        company_data,
                        "Irrelevant",
                        reason
                    )

                    continue

                # ---------------------------------------------
                # 6.5 Discovery duplicate checking
                # ---------------------------------------------

                if (
                    normalized_name in seen_names
                    or (
                        normalized_website
                        and normalized_website in seen_websites
                    )
                ):

                    duplicate_count += 1
                    discovery_duplicates += 1

                    continue

                # Mark as seen after relevance passes

                seen_names.add(normalized_name)

                if normalized_website:
                    seen_websites.add(normalized_website)

                # ---------------------------------------------
                # 6.6 Store discovery classification
                # ---------------------------------------------

                company_data["business_type"] = (
                    relevance_data.get("business_type")
                    or "Needs Research"
                )

                company_data["discovery_classification"] = (
                    relevance_data.get("classification")
                    or "Candidate"
                )

                company_data["discovery_reason"] = (
                    relevance_data.get("reason")
                    or "Industrial candidate requires research"
                )

                # ---------------------------------------------
                # 6.7 Database duplicate checking
                # ---------------------------------------------

                # if self.company_exists(
                #     company_data,
                #     existing_names,
                #     existing_websites
                # ):

                #     duplicate_count += 1
                #     database_duplicates += 1

                #     continue

                if self.company_exists(
                    company_data,
                    existing_names,
                    existing_websites
                ):

                    duplicate_count += 1
                    database_duplicates += 1

                    add_filter_reason(
                        "Company already exists in database"
                    )

                    add_rejected_sample(
                        company_data,
                        "Duplicate",
                        "Company already exists in database"
                    )

                    continue


                # ---------------------------------------------
                # 6.8 Calculate preliminary potential
                # ---------------------------------------------

                potential_data = self.calculate_potential(
                    company_data,
                    target_industries
                )

                if not isinstance(potential_data, dict):

                    skipped_count += 1

                    add_filter_reason(
                        "Potential calculation returned invalid data"
                    )

                    continue

                # ---------------------------------------------
                # 6.9 Save company and lead
                # ---------------------------------------------

                company = self.save_company(
                    db,
                    company_data,
                    relevance_data,
                    potential_data
                )

                if not company:

                    skipped_count += 1

                    add_filter_reason(
                        "Company or lead could not be saved"
                    )

                    continue

                # ---------------------------------------------
                # 6.10 Prepare saved company response
                # ---------------------------------------------

                saved_companies.append({

                    "company_id": company.company_id,

                    "company_name": company.company_name,

                    "industry": company.industry,

                    "source": company.source,

                    "business_type": relevance_data.get(
                        "business_type",
                        "Needs Research"
                    ),

                    "city": company.city,

                    "website": company.website,

                    "classification": relevance_data.get(
                        "classification",
                        "Candidate"
                    ),

                    "potential": company.potential_level,

                    "score": float(
                        company.potential_score or 0
                    ),

                    "potential_reason": company.potential_reason,

                    "potential_confidence": float(
                        company.potential_confidence or 0
                    ),

                    "discovery_reason": relevance_data.get(
                        "reason",
                        ""
                    ),

                    "research_status": company.research_status,

                    "matching_industries": relevance_data.get(
                        "matching_terms",
                        []
                    ),

                    "industry_matches": relevance_data.get(
                        "industry_matches",
                        []
                    ),

                    "description_matches": relevance_data.get(
                        "description_matches",
                        []
                    )

                })

                # Update database duplicate tracking
                # after successful save

                # existing_names.add(normalized_name)


                if normalized_name:
                    existing_names.add(normalized_name)

                if normalized_website:
                    existing_websites.add(normalized_website)

            # =================================================
            # STEP 7: COMMIT DATABASE TRANSACTION
            # =================================================

            db.commit()

            # =================================================
            # STEP 8: BUSINESS TYPE COUNTS
            # =================================================

            business_type_counts = {}

            for company in saved_companies:

                business_type = company["business_type"]

                business_type_counts[business_type] = (
                    business_type_counts.get(business_type, 0) + 1
                )

            # =================================================
            # STEP 9: POTENTIAL COUNTS
            # =================================================

            potential_counts = {}

            for company in saved_companies:

                potential = company["potential"]

                potential_counts[potential] = (
                    potential_counts.get(potential, 0) + 1
                )

            # =================================================
            # STEP 10: FINAL RESPONSE
            # =================================================

            return {

                "status": "success",

                "message": (
                    "Buyer Discovery completed successfully. "
                    "Discovered companies require independent research "
                    "before buyer verification or outreach."
                ),

                "location": location_data.get("display_name"),

                "radius_km": radius_km,

                "active_products_used": len(active_products),

                "target_industries": target_industries,

                "total_results_found": len(discovered_elements),

                "companies_saved": len(saved_companies),

                "duplicates_skipped": duplicate_count,

                "database_duplicates": database_duplicates,

                "discovery_duplicates": discovery_duplicates,

                "irrelevant_records_filtered": irrelevant_records_filtered,

                "invalid_names_filtered": invalid_names_filtered,

                "records_skipped": skipped_count,

                "business_type_counts": business_type_counts,

                "potential_counts": potential_counts,

                "source_status": source_status,

                "filter_reasons": filter_reasons,

                "rejected_samples": rejected_samples,

                "companies": saved_companies

            }

        except Exception:

            db.rollback()
            raise


# =====================================================
# AGENT INSTANCE
# =====================================================

buyer_discovery_agent = BuyerDiscoveryAgent()
