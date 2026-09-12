# Design Document: Multi-Agent Government Intelligence Pipeline

## Overview

The Multi-Agent Government Intelligence Pipeline is a production-grade, modular system designed for comprehensive web intelligence gathering and analysis. The system ingests URLs from diverse sources (news, social media, blogs, PDFs, videos), crawls and extracts data in parallel without detection, classifies and normalizes all data types into structured JSON, stores raw data with metadata in PostgreSQL, generates embeddings for vector search in Qdrant, and exposes a RAG-powered chatbot for forward-looking analytical reports.

The architecture follows a strict modular design where each agent operates independently and can be edited, replaced, or tested without breaking the pipeline. Module 2 (Crawler) is already implemented using crawl4ai with Docker containerization. This design covers the remaining modules: Admin Panel, Data Classification, JSON Normalization, PostgreSQL Storage, Embedding Generation with Qdrant, and RAG Chatbot with Report Generation.

## Architecture

```mermaid
graph TD
    A[Admin Panel - Module 1] -->|Submit URLs| B[Task Queue]
    B -->|Dispatch| C[Crawler Agent - Module 2]
    C -->|Raw Data| D[Classification Agent - Module 3]
    D -->|Typed Data| E[JSON Normalizer - Module 4]
    E -->|Structured JSON| F[PostgreSQL Storage - Module 5]
    F -->|Text Content| G[Embedding Generator - Module 6]
    G -->|Vectors| H[Qdrant Vector DB]
    F -->|Context| I[RAG Chatbot - Module 7]
    H -->|Semantic Search| I
    I -->|Reports| J[User Interface]
    
    style C fill:#90EE90
    style A fill:#FFB6C1
    style D fill:#FFB6C1
    style E fill:#FFB6C1
    style F fill:#FFB6C1
    style G fill:#FFB6C1
    style I fill:#FFB6C1
```

## Main Workflow Sequence

```mermaid
sequenceDiagram
    participant Admin as Admin Panel
    participant Queue as Task Queue
    participant Crawler as Crawler Agent
    participant Classifier as Classification Agent
    participant Normalizer as JSON Normalizer
    participant DB as PostgreSQL
    participant Embedder as Embedding Generator
    participant Vector as Qdrant
    participant RAG as RAG Chatbot
    
    Admin->>Queue: Submit URL batch
    Queue->>Crawler: Dispatch crawl task
    Crawler->>Crawler: Extract content (HTML, PDF, video, etc.)
    Crawler->>Classifier: Raw data + metadata
    Classifier->>Classifier: Detect data type
    Classifier->>Normalizer: Typed data
    Normalizer->>Normalizer: Transform to JSON schema
    Normalizer->>DB: Store structured data
    DB->>Embedder: Trigger embedding generation
    Embedder->>Embedder: Generate vectors
    Embedder->>Vector: Store embeddings
    Admin->>RAG: Query for analysis
    RAG->>Vector: Semantic search
    RAG->>DB: Retrieve context
    RAG->>Admin: Generate report
```

## Components and Interfaces

### Module 1: Admin Panel

**Purpose**: Provides user interface for URL submission, role-based access control, and system monitoring.

**Interface**:
```python
from typing import List, Dict, Optional
from enum import Enum
from datetime import datetime

class UserRole(Enum):
    SUPERUSER = "superuser"
    USER = "user"

class User:
    id: str
    username: str
    role: UserRole
    created_at: datetime

class URLSubmission:
    id: str
    url: str
    source_type: str  # "news", "social", "pdf", etc.
    submitted_by: str  # user_id
    status: str  # "pending", "processing", "completed", "failed"
    submitted_at: datetime

class AdminPanelInterface:
    def authenticate_user(self, username: str, password: str) -> Optional[User]:
        """Authenticate user and return user object"""
        pass
    
    def submit_urls(self, urls: List[str], user_id: str, source_type: str) -> List[URLSubmission]:
        """Submit batch of URLs for processing"""
        pass
    
    def get_submission_status(self, submission_id: str) -> Dict:
        """Get status of URL submission"""
        pass
    
    def list_submissions(self, user_id: str, filters: Dict) -> List[URLSubmission]:
        """List submissions with optional filters"""
        pass
```

**Responsibilities**:
- User authentication and authorization
- URL batch submission interface
- Task status monitoring dashboard
- Role-based access control (superuser can see all, user sees own)


### Module 2: Crawler Agent (Already Implemented)

**Purpose**: Crawls URLs and extracts raw content without detection.

**Interface**:
```python
class CrawlerResult:
    url: str
    html_content: Optional[str]
    markdown_content: Optional[str]
    screenshot: Optional[bytes]
    network_intel: Dict
    crawl_timestamp: datetime
    success: bool
    error_message: Optional[str]

class CrawlerInterface:
    async def crawl(self, url: str) -> CrawlerResult:
        """Crawl URL and return raw extracted data"""
        pass
```

**Responsibilities**:
- Stealth web crawling using crawl4ai
- Network intelligence gathering (DNS, WHOIS, geolocation)
- Screenshot capture
- HTML and markdown extraction


### Module 3: Data Classification Agent

**Purpose**: Analyzes raw data and classifies content type for appropriate parsing.

**Interface**:
```python
from enum import Enum

class ContentType(Enum):
    HTML = "html"
    PDF = "pdf"
    IMAGE = "image"
    VIDEO = "video"
    AUDIO = "audio"
    JSON = "json"
    XML = "xml"
    SOCIAL_MEDIA = "social_media"
    NEWS_ARTICLE = "news_article"
    BLOG_POST = "blog_post"
    UNKNOWN = "unknown"

class ClassifiedData:
    content_type: ContentType
    raw_data: bytes
    metadata: Dict
    confidence: float
    detected_language: Optional[str]
    mime_type: str


class ClassificationInterface:
    def classify(self, crawler_result: CrawlerResult) -> ClassifiedData:
        """Classify content type from crawler output"""
        pass
    
    def detect_language(self, text: str) -> str:
        """Detect language of text content"""
        pass
    
    def extract_metadata(self, data: bytes, content_type: ContentType) -> Dict:
        """Extract type-specific metadata"""
        pass
```

**Responsibilities**:
- Content type detection (HTML, PDF, image, video, audio, JSON, etc.)
- MIME type identification
- Language detection
- Metadata extraction (author, publish date, title, etc.)
- Confidence scoring for classification


### Module 4: JSON Normalizer

**Purpose**: Transforms classified data into standardized JSON schema.

**Interface**:
```python
class NormalizedDocument:
    id: str
    url: str
    title: str
    content: str
    content_type: ContentType
    source_type: str
    author: Optional[str]
    publish_date: Optional[datetime]
    extracted_entities: List[Dict]
    language: str
    metadata: Dict
    raw_data_reference: str
    normalized_at: datetime

class NormalizerInterface:
    def normalize(self, classified_data: ClassifiedData) -> NormalizedDocument:
        """Transform classified data to normalized JSON"""
        pass
    
    def extract_entities(self, text: str) -> List[Dict]:
        """Extract named entities (people, orgs, locations)"""
        pass

    
    def parse_pdf(self, pdf_data: bytes) -> str:
        """Extract text from PDF"""
        pass
    
    def parse_image(self, image_data: bytes) -> str:
        """Extract text from image using OCR"""
        pass
    
    def parse_video(self, video_url: str) -> Dict:
        """Extract metadata and transcription from video"""
        pass
```

**Responsibilities**:
- Transform all data types to unified JSON schema
- Text extraction from PDFs, images (OCR), videos (transcription)
- Named entity recognition
- Structured data extraction (dates, authors, titles)
- Schema validation


### Module 5: PostgreSQL Storage Layer

**Purpose**: Persists raw and normalized data with efficient querying capabilities.

**Interface**:
```python
class StorageInterface:
    def store_raw_data(self, crawler_result: CrawlerResult) -> str:
        """Store raw crawler output, return reference ID"""
        pass
    
    def store_normalized_data(self, document: NormalizedDocument) -> str:
        """Store normalized document, return document ID"""
        pass
    
    def get_document(self, document_id: str) -> Optional[NormalizedDocument]:
        """Retrieve document by ID"""
        pass
    
    def query_documents(self, filters: Dict, limit: int = 100) -> List[NormalizedDocument]:
        """Query documents with filters"""
        pass
    
    def update_status(self, submission_id: str, status: str, error: Optional[str] = None):
        """Update processing status"""
        pass
```


**Responsibilities**:
- Store raw crawler output (HTML, screenshots, network intel)
- Store normalized JSON documents
- Maintain URL submission tracking
- Provide efficient querying by date, source, content type
- Handle database migrations and schema evolution


### Module 6: Embedding Generator + Qdrant Integration

**Purpose**: Generates vector embeddings and stores them in Qdrant for semantic search.

**Interface**:
```python
class EmbeddingInterface:
    def generate_embedding(self, text: str) -> List[float]:
        """Generate vector embedding for text"""
        pass
    
    def store_embedding(self, document_id: str, embedding: List[float], metadata: Dict):
        """Store embedding in Qdrant"""
        pass
    
    def batch_generate_embeddings(self, documents: List[NormalizedDocument]):
        """Generate and store embeddings for multiple documents"""
        pass
    
    def semantic_search(self, query: str, limit: int = 10, filters: Dict = None) -> List[Dict]:
        """Search for similar documents using vector similarity"""
        pass
```


**Responsibilities**:
- Generate embeddings using transformer models (e.g., sentence-transformers)
- Store vectors in Qdrant with metadata
- Provide semantic search capabilities
- Handle batch embedding generation
- Maintain embedding model versioning


### Module 7: RAG Chatbot + Report Generator

**Purpose**: Provides conversational interface for intelligence analysis with report generation.

**Interface**:
```python
class ChatMessage:
    role: str  # "user" or "assistant"
    content: str
    timestamp: datetime

class AnalysisReport:
    query: str
    summary: str
    key_findings: List[str]
    sources: List[Dict]
    forward_looking_insights: List[str]
    generated_at: datetime
    confidence_score: float

class RAGInterface:
    def chat(self, message: str, conversation_history: List[ChatMessage]) -> str:
        """Process chat message and return response"""
        pass
    
    def generate_report(self, query: str, filters: Dict = None) -> AnalysisReport:
        """Generate analytical report based on query"""
        pass

    
    def retrieve_context(self, query: str, top_k: int = 5) -> List[NormalizedDocument]:
        """Retrieve relevant documents for query"""
        pass
```

**Responsibilities**:
- Conversational interface for intelligence queries
- Semantic search using Qdrant embeddings
- Context retrieval from PostgreSQL
- LLM-powered report generation
- Forward-looking analysis and insights
- Source citation and confidence scoring


## Data Models

### Database Schema (PostgreSQL)

```python
# users table
class UserModel:
    id: str  # UUID primary key
    username: str  # unique
    password_hash: str
    role: str  # "superuser" or "user"
    created_at: datetime
    last_login: datetime

# url_submissions table
class URLSubmissionModel:
    id: str  # UUID primary key
    url: str
    source_type: str
    submitted_by: str  # foreign key to users.id
    status: str  # "pending", "processing", "completed", "failed"
    error_message: str  # nullable
    submitted_at: datetime
    completed_at: datetime  # nullable


# raw_data table
class RawDataModel:
    id: str  # UUID primary key
    submission_id: str  # foreign key to url_submissions.id
    html_content: str  # text, nullable
    markdown_content: str  # text, nullable
    screenshot_path: str  # file path, nullable
    network_intel: dict  # JSONB
    crawl_timestamp: datetime
    success: bool

# normalized_documents table
class NormalizedDocumentModel:
    id: str  # UUID primary key
    raw_data_id: str  # foreign key to raw_data.id
    url: str
    title: str
    content: str  # text
    content_type: str
    source_type: str
    author: str  # nullable
    publish_date: datetime  # nullable
    extracted_entities: dict  # JSONB
    language: str
    metadata: dict  # JSONB
    normalized_at: datetime
    embedding_generated: bool  # default false
```


**Validation Rules**:
- `username` must be unique and 3-50 characters
- `url` must be valid URL format
- `status` must be one of: "pending", "processing", "completed", "failed"
- `role` must be one of: "superuser", "user"
- `content_type` must be valid ContentType enum value
- `language` must be ISO 639-1 language code

### Qdrant Collection Schema

```python
class QdrantPointSchema:
    id: str  # document_id from PostgreSQL
    vector: List[float]  # embedding vector (e.g., 384 or 768 dimensions)
    payload: {
        "document_id": str,
        "url": str,
        "title": str,
        "content_preview": str,  # first 500 chars
        "content_type": str,
        "source_type": str,
        "publish_date": str,  # ISO format
        "language": str,
        "normalized_at": str  # ISO format
    }
```


## Algorithmic Pseudocode

### Main Pipeline Processing Algorithm

```python
async def process_url_submission(submission: URLSubmission) -> None:
    """
    Main pipeline orchestration algorithm
    
    Preconditions:
    - submission.url is valid and accessible
    - submission.status is "pending"
    - All module interfaces are initialized
    
    Postconditions:
    - submission.status is either "completed" or "failed"
    - If completed: data is stored in PostgreSQL and Qdrant
    - If failed: error_message is populated
    
    Loop Invariants: N/A (no loops in main flow)
    """
    try:
        # Update status to processing
        await storage.update_status(submission.id, "processing")
        
        # Step 1: Crawl URL
        crawler_result = await crawler.crawl(submission.url)
        
        if not crawler_result.success:
            raise Exception(f"Crawl failed: {crawler_result.error_message}")

        
        # Step 2: Store raw data
        raw_data_id = await storage.store_raw_data(crawler_result)
        
        # Step 3: Classify content
        classified_data = classifier.classify(crawler_result)
        
        # Step 4: Normalize to JSON
        normalized_doc = normalizer.normalize(classified_data)
        normalized_doc.raw_data_reference = raw_data_id
        
        # Step 5: Store normalized document
        document_id = await storage.store_normalized_data(normalized_doc)
        
        # Step 6: Generate and store embedding
        embedding = embedder.generate_embedding(normalized_doc.content)
        await embedder.store_embedding(document_id, embedding, normalized_doc.metadata)
        
        # Step 7: Mark as completed
        await storage.update_status(submission.id, "completed")
        
    except Exception as e:
        await storage.update_status(submission.id, "failed", str(e))
        raise
```


### Content Classification Algorithm

```python
def classify_content(crawler_result: CrawlerResult) -> ClassifiedData:
    """
    Classify content type from crawler output
    
    Preconditions:
    - crawler_result is not None
    - crawler_result.success is True
    
    Postconditions:
    - Returns ClassifiedData with valid content_type
    - confidence score is between 0.0 and 1.0
    - mime_type is populated
    
    Loop Invariants: N/A
    """
    # Initialize classification result
    classified = ClassifiedData()
    classified.raw_data = crawler_result.html_content.encode() if crawler_result.html_content else b""
    classified.metadata = crawler_result.network_intel
    
    # Detect MIME type from content
    mime_type = detect_mime_type(classified.raw_data)
    classified.mime_type = mime_type

    
    # Classification logic with confidence scoring
    if mime_type.startswith("text/html"):
        # Analyze HTML structure for specific content types
        if contains_social_media_patterns(crawler_result.html_content):
            classified.content_type = ContentType.SOCIAL_MEDIA
            classified.confidence = 0.9
        elif contains_news_patterns(crawler_result.html_content):
            classified.content_type = ContentType.NEWS_ARTICLE
            classified.confidence = 0.85
        elif contains_blog_patterns(crawler_result.html_content):
            classified.content_type = ContentType.BLOG_POST
            classified.confidence = 0.8
        else:
            classified.content_type = ContentType.HTML
            classified.confidence = 0.95
    
    elif mime_type == "application/pdf":
        classified.content_type = ContentType.PDF
        classified.confidence = 1.0
    
    elif mime_type.startswith("image/"):
        classified.content_type = ContentType.IMAGE
        classified.confidence = 1.0

    
    elif mime_type.startswith("video/"):
        classified.content_type = ContentType.VIDEO
        classified.confidence = 1.0
    
    elif mime_type.startswith("audio/"):
        classified.content_type = ContentType.AUDIO
        classified.confidence = 1.0
    
    elif mime_type == "application/json":
        classified.content_type = ContentType.JSON
        classified.confidence = 1.0
    
    else:
        classified.content_type = ContentType.UNKNOWN
        classified.confidence = 0.5
    
    # Detect language if text content available
    if crawler_result.markdown_content:
        classified.detected_language = detect_language(crawler_result.markdown_content)
    
    return classified
```


### JSON Normalization Algorithm

```python
def normalize_to_json(classified_data: ClassifiedData) -> NormalizedDocument:
    """
    Transform classified data to normalized JSON schema
    
    Preconditions:
    - classified_data.content_type is valid
    - classified_data.raw_data is not empty
    
    Postconditions:
    - Returns NormalizedDocument with all required fields populated
    - content field contains extracted text
    - extracted_entities is a valid list
    
    Loop Invariants:
    - For entity extraction loop: all processed entities are valid
    """
    doc = NormalizedDocument()
    doc.id = generate_uuid()
    doc.content_type = classified_data.content_type
    doc.metadata = classified_data.metadata
    doc.language = classified_data.detected_language or "unknown"
    doc.normalized_at = datetime.now()

    
    # Content extraction based on type
    if classified_data.content_type == ContentType.PDF:
        doc.content = extract_text_from_pdf(classified_data.raw_data)
        doc.title = extract_pdf_title(classified_data.raw_data)
        doc.author = extract_pdf_author(classified_data.raw_data)
        doc.publish_date = extract_pdf_date(classified_data.raw_data)
    
    elif classified_data.content_type == ContentType.IMAGE:
        doc.content = extract_text_from_image_ocr(classified_data.raw_data)
        doc.title = "Image content"
    
    elif classified_data.content_type == ContentType.VIDEO:
        video_metadata = extract_video_metadata(classified_data.raw_data)
        doc.content = video_metadata.get("transcription", "")
        doc.title = video_metadata.get("title", "Video content")
        doc.author = video_metadata.get("author")
        doc.publish_date = video_metadata.get("upload_date")

    
    elif classified_data.content_type in [ContentType.HTML, ContentType.NEWS_ARTICLE, 
                                           ContentType.BLOG_POST, ContentType.SOCIAL_MEDIA]:
        html = classified_data.raw_data.decode('utf-8')
        doc.content = extract_main_content(html)
        doc.title = extract_html_title(html)
        doc.author = extract_html_author(html)
        doc.publish_date = extract_html_date(html)
    
    elif classified_data.content_type == ContentType.JSON:
        json_data = json.loads(classified_data.raw_data)
        doc.content = json.dumps(json_data, indent=2)
        doc.title = json_data.get("title", "JSON data")
    
    else:
        doc.content = classified_data.raw_data.decode('utf-8', errors='ignore')
        doc.title = "Unknown content"
    
    # Extract named entities
    doc.extracted_entities = extract_entities(doc.content)
    
    return doc
```


### RAG Report Generation Algorithm

```python
async def generate_analytical_report(query: str, filters: Dict = None) -> AnalysisReport:
    """
    Generate forward-looking analytical report using RAG
    
    Preconditions:
    - query is non-empty string
    - Qdrant and PostgreSQL are accessible
    - LLM service is available
    
    Postconditions:
    - Returns AnalysisReport with all fields populated
    - sources list contains at least 1 document (if available)
    - confidence_score is between 0.0 and 1.0
    
    Loop Invariants:
    - For document retrieval loop: all retrieved docs are valid
    """
    report = AnalysisReport()
    report.query = query
    report.generated_at = datetime.now()
    
    # Step 1: Generate query embedding
    query_embedding = embedder.generate_embedding(query)

    
    # Step 2: Semantic search in Qdrant
    search_results = await embedder.semantic_search(
        query=query,
        limit=10,
        filters=filters
    )
    
    # Step 3: Retrieve full documents from PostgreSQL
    document_ids = [result["id"] for result in search_results]
    documents = []
    for doc_id in document_ids:
        doc = await storage.get_document(doc_id)
        if doc:
            documents.append(doc)
    
    # Step 4: Build context for LLM
    context = build_context_from_documents(documents)
    
    # Step 5: Generate report using LLM
    prompt = f"""
    Based on the following intelligence data, generate a comprehensive analytical report.
    
    Query: {query}
    
    Context:
    {context}

    
    Provide:
    1. Executive summary
    2. Key findings (bullet points)
    3. Forward-looking insights and predictions
    4. Confidence assessment
    """
    
    llm_response = await call_llm(prompt)
    
    # Step 6: Parse LLM response
    report.summary = extract_summary(llm_response)
    report.key_findings = extract_key_findings(llm_response)
    report.forward_looking_insights = extract_insights(llm_response)
    report.confidence_score = calculate_confidence(documents, search_results)
    
    # Step 7: Add source citations
    report.sources = [
        {
            "document_id": doc.id,
            "title": doc.title,
            "url": doc.url,
            "publish_date": doc.publish_date,
            "relevance_score": search_results[i]["score"]
        }
        for i, doc in enumerate(documents)
    ]
    
    return report
```


## Key Functions with Formal Specifications

### Function: process_url_batch()

```python
async def process_url_batch(urls: List[str], user_id: str, source_type: str) -> List[URLSubmission]:
    """Process batch of URLs in parallel"""
    pass
```

**Preconditions:**
- `urls` is non-empty list of valid URL strings
- `user_id` exists in users table
- `source_type` is valid source type string

**Postconditions:**
- Returns list of URLSubmission objects with status "pending"
- Each URL has corresponding submission record in database
- Task queue contains entries for each URL

**Loop Invariants:**
- All created submissions have valid IDs
- All submissions belong to specified user_id


### Function: extract_entities()

```python
def extract_entities(text: str) -> List[Dict]:
    """Extract named entities from text using NER"""
    pass
```

**Preconditions:**
- `text` is non-empty string
- NER model is loaded and available

**Postconditions:**
- Returns list of entity dictionaries
- Each entity has keys: "text", "type", "start", "end"
- Entity types are from predefined set: PERSON, ORG, LOC, DATE, etc.
- No overlapping entities in result

**Loop Invariants:**
- All processed entities have valid start/end positions
- Entity positions are within text bounds


### Function: semantic_search()

```python
async def semantic_search(query: str, limit: int = 10, filters: Dict = None) -> List[Dict]:
    """Search for similar documents using vector similarity"""
    pass
```

**Preconditions:**
- `query` is non-empty string
- `limit` is positive integer
- Qdrant collection exists and contains vectors
- Embedding model is available

**Postconditions:**
- Returns list of up to `limit` results
- Each result has keys: "id", "score", "payload"
- Results are sorted by score in descending order
- All scores are between 0.0 and 1.0

**Loop Invariants:**
- All retrieved results have valid document IDs
- Scores maintain descending order throughout iteration


## Example Usage

### Example 1: Submit URLs and Process Pipeline

```python
# Initialize all modules
admin_panel = AdminPanel()
crawler = CrawlerAgent()
classifier = ClassificationAgent()
normalizer = JSONNormalizer()
storage = PostgreSQLStorage()
embedder = EmbeddingGenerator()
rag = RAGChatbot()

# Authenticate user
user = admin_panel.authenticate_user("analyst1", "secure_password")

# Submit batch of URLs
urls = [
    "https://news.example.com/article1",
    "https://twitter.com/source/status/123",
    "https://example.com/report.pdf"
]
submissions = admin_panel.submit_urls(urls, user.id, "news")

# Process each submission (runs in background workers)
for submission in submissions:
    await process_url_submission(submission)
```


### Example 2: Generate Intelligence Report

```python
# Query for analysis
query = "What are the emerging trends in cybersecurity threats?"

# Generate report
report = await rag.generate_report(
    query=query,
    filters={"source_type": "news", "language": "en"}
)

# Display results
print(f"Summary: {report.summary}")
print(f"\nKey Findings:")
for finding in report.key_findings:
    print(f"  - {finding}")

print(f"\nForward-Looking Insights:")
for insight in report.forward_looking_insights:
    print(f"  - {insight}")

print(f"\nSources ({len(report.sources)}):")
for source in report.sources:
    print(f"  - {source['title']} ({source['url']})")
    print(f"    Relevance: {source['relevance_score']:.2f}")
```


### Example 3: Conversational Chat Interface

```python
# Initialize conversation
conversation_history = []

# User asks question
user_message = "Tell me about recent developments in AI regulation"
conversation_history.append(ChatMessage(role="user", content=user_message, timestamp=datetime.now()))

# Get response
response = await rag.chat(user_message, conversation_history)
conversation_history.append(ChatMessage(role="assistant", content=response, timestamp=datetime.now()))

print(f"Assistant: {response}")

# Follow-up question
user_message = "Which countries are leading these efforts?"
conversation_history.append(ChatMessage(role="user", content=user_message, timestamp=datetime.now()))

response = await rag.chat(user_message, conversation_history)
conversation_history.append(ChatMessage(role="assistant", content=response, timestamp=datetime.now()))

print(f"Assistant: {response}")
```


## Correctness Properties

*A property is a characteristic or behavior that should hold true across all valid executions of a system—essentially, a formal statement about what the system should do. Properties serve as the bridge between human-readable specifications and machine-verifiable correctness guarantees.*

### Property 1: Pipeline Completeness

*For any* URL submission with status "completed", all pipeline stages must have executed and created corresponding records in raw_data, normalized_documents, and Qdrant embeddings.

**Validates: Requirements 11.7, 11.8**

### Property 2: Referential Integrity

*For any* normalized document, the referenced raw_data_id must exist in the raw_data table, and for any raw_data record, the referenced submission_id must exist in url_submissions.

**Validates: Requirements 6.3**

### Property 3: Embedding Consistency

*For any* document marked as embedding_generated=True, a corresponding vector must exist in Qdrant with matching document ID.

**Validates: Requirements 7.8, 8.5**

### Property 4: Role-Based Access Control

*For any* regular user (non-superuser) and any URL submission, the user can access the submission if and only if they are the submitter; for any superuser, they can access all submissions.

**Validates: Requirements 1.3, 1.4**

### Property 5: Search Result Ordering

*For any* semantic search results list, the relevance scores must be in descending order (each result's score ≥ the next result's score).

**Validates: Requirements 8.3**

### Property 6: Content Type Validity

*For any* classified data, the content_type must be one of the valid ContentType enum values (HTML, PDF, IMAGE, VIDEO, AUDIO, JSON, XML, SOCIAL_MEDIA, NEWS_ARTICLE, BLOG_POST, UNKNOWN).

**Validates: Requirements 4.10, 6.9**

### Property 7: Embedding Dimension Consistency

*For any* two embeddings generated by the Embedding_Generator, they must have identical vector dimensions.

**Validates: Requirements 7.2**

### Property 8: Embedding Determinism

*For any* text content, generating embeddings twice should produce identical vectors (same input → same output).

**Validates: Requirements 7.7**

### Property 9: Storage Round-Trip

*For any* normalized document, storing it then retrieving it by ID should return an equivalent document with all fields preserved.

**Validates: Requirements 6.4**

### Property 10: Entity Non-Overlap

*For any* list of extracted entities from text, no two entities should have overlapping character positions (start/end ranges).

**Validates: Requirements 5.8**

### Property 11: Score Range Validity

*For any* semantic search results, all relevance scores must be between 0.0 and 1.0 inclusive; for any analysis report, the confidence_score must be between 0.0 and 1.0 inclusive.

**Validates: Requirements 8.6, 10.6**

### Property 12: Report Source Validity

*For any* analysis report, all document IDs cited in the sources list must exist in the normalized_documents table.

**Validates: Requirements 10.5**

### Property 13: Submission Ownership

*For any* URL submission, the submitted_by field must reference a valid user ID that exists in the users table.

**Validates: Requirements 2.3**

### Property 14: Password Security

*For any* stored user password, it must be hashed using bcrypt with cost factor 12 (not stored in plaintext).

**Validates: Requirements 1.5, 14.1**

### Property 15: Status Transition Validity

*For any* URL submission, the status must be one of: "pending", "processing", "completed", or "failed"; and status transitions must follow the valid flow (pending → processing → completed/failed).

**Validates: Requirements 6.6, 11.1, 11.7**

### Property 16: Cache Consistency

*For any* URL crawled within 24 hours, re-crawling should return cached results; for any search query executed within 1 hour, re-executing should return cached results.

**Validates: Requirements 13.1, 13.3, 13.5**

### Property 17: Input Validation

*For any* invalid URL submitted, the Admin_Panel must reject it with a validation error; for any invalid content_type or user role, the Storage_Layer must reject it with a validation error.

**Validates: Requirements 2.2, 6.9, 6.10**

### Property 18: Error Logging Completeness

*For any* error that occurs in the pipeline, a log entry must be created containing severity level, component, error message, and stack trace.

**Validates: Requirements 11.9, 15.3**

### Property 19: Authentication Logging

*For any* authentication attempt, a log entry must be created containing username, timestamp, and success/failure outcome.

**Validates: Requirements 14.7, 15.4**

### Property 20: Crawler Retry Behavior

*For any* crawler failure, the system must retry up to 3 times with exponential backoff before marking the submission as permanently failed.

**Validates: Requirements 11.6**


### Property 7: Idempotency
Processing the same URL multiple times should not create duplicate normalized documents:
```python
∀ url ∈ URLs, t1, t2 ∈ Timestamps:
    process(url, t1) ∧ process(url, t2) ⟹
        |{doc ∈ NormalizedDocuments: doc.url == url}| ≥ 1
```

### Property 8: Report Source Validity
All sources cited in a report must exist in the database:
```python
∀ report ∈ AnalysisReports, source ∈ report.sources:
    ∃ doc ∈ NormalizedDocuments: doc.id == source.document_id
```

## Error Handling

### Error Scenario 1: Crawler Failure

**Condition**: Target URL is unreachable, times out, or returns error status
**Response**: 
- Log error details (status code, timeout, network error)
- Update submission status to "failed" with error message
- Do not proceed to classification stage
**Recovery**: 
- Implement exponential backoff retry (3 attempts)
- If all retries fail, mark as permanently failed
- Allow manual retry from admin panel


### Error Scenario 2: Classification Failure

**Condition**: Content type cannot be determined or is corrupted
**Response**:
- Classify as ContentType.UNKNOWN
- Set confidence score to 0.0
- Log warning with content sample
- Continue to normalization stage
**Recovery**:
- Normalizer handles UNKNOWN type with best-effort text extraction
- Store raw data for manual review
- Flag for human classification

### Error Scenario 3: Database Connection Loss

**Condition**: PostgreSQL or Qdrant becomes unavailable
**Response**:
- Catch connection exceptions
- Queue failed operations in Redis/memory buffer
- Return error to user with retry message
**Recovery**:
- Implement connection pooling with health checks
- Retry failed operations when connection restored
- Alert system administrators


### Error Scenario 4: Embedding Generation Failure

**Condition**: Embedding model fails or returns invalid vectors
**Response**:
- Log error with document ID
- Mark document as embedding_generated = False
- Store document without embedding
- Continue pipeline (document still searchable by metadata)
**Recovery**:
- Implement background job to retry failed embeddings
- Allow batch re-embedding of failed documents
- Monitor embedding service health

### Error Scenario 5: LLM Service Unavailable

**Condition**: RAG chatbot cannot reach LLM API
**Response**:
- Return error message to user
- Provide fallback response with retrieved documents only
- Log service outage
**Recovery**:
- Implement LLM service failover (multiple providers)
- Cache common queries
- Degrade gracefully to keyword search if needed


## Testing Strategy

### Unit Testing Approach

Each module must have comprehensive unit tests covering:

**Module 1 (Admin Panel)**:
- User authentication with valid/invalid credentials
- Role-based access control enforcement
- URL submission validation
- Status tracking accuracy

**Module 3 (Classification Agent)**:
- Content type detection for all supported types
- Confidence scoring accuracy
- Language detection correctness
- Edge cases: empty content, corrupted data, mixed content

**Module 4 (JSON Normalizer)**:
- Schema validation for all content types
- Entity extraction accuracy
- PDF text extraction
- OCR accuracy for images
- Video transcription handling


**Module 5 (PostgreSQL Storage)**:
- CRUD operations correctness
- Foreign key constraint enforcement
- Query performance with large datasets
- Transaction rollback on errors

**Module 6 (Embedding Generator)**:
- Embedding vector dimensions consistency
- Qdrant storage and retrieval accuracy
- Semantic search relevance
- Batch processing efficiency

**Module 7 (RAG Chatbot)**:
- Context retrieval accuracy
- Report generation completeness
- Source citation correctness
- Conversation history management

**Test Coverage Goal**: Minimum 80% code coverage for all modules


### Property-Based Testing Approach

**Property Test Library**: Hypothesis (Python)

**Key Properties to Test**:

1. **Pipeline Idempotency**: Processing the same URL multiple times produces consistent results
   ```python
   @given(url=st.text(min_size=10))
   def test_pipeline_idempotency(url):
       result1 = process_url(url)
       result2 = process_url(url)
       assert result1.content == result2.content
   ```

2. **Embedding Consistency**: Same text always produces same embedding vector
   ```python
   @given(text=st.text(min_size=1, max_size=1000))
   def test_embedding_consistency(text):
       emb1 = generate_embedding(text)
       emb2 = generate_embedding(text)
       assert np.allclose(emb1, emb2)
   ```

3. **Search Result Ordering**: Results are always sorted by relevance
   ```python
   @given(query=st.text(min_size=1))
   def test_search_ordering(query):
       results = semantic_search(query)
       scores = [r['score'] for r in results]
       assert scores == sorted(scores, reverse=True)
   ```


4. **Classification Determinism**: Same content always gets same classification
   ```python
   @given(content=st.binary(min_size=100))
   def test_classification_determinism(content):
       result1 = classify(content)
       result2 = classify(content)
       assert result1.content_type == result2.content_type
   ```

5. **User Authorization**: Non-superusers can only access their own data
   ```python
   @given(user_role=st.sampled_from(['user', 'superuser']))
   def test_authorization(user_role):
       user = create_user(role=user_role)
       other_submission = create_submission(other_user_id)
       can_access = check_access(user, other_submission)
       assert can_access == (user_role == 'superuser')
   ```


### Integration Testing Approach

**End-to-End Pipeline Tests**:
1. Submit URL → Verify data appears in PostgreSQL and Qdrant
2. Submit batch of URLs → Verify parallel processing completes
3. Query RAG chatbot → Verify relevant documents retrieved
4. Generate report → Verify all sources are valid

**Module Integration Tests**:
1. Crawler → Classifier: Verify crawler output is valid classifier input
2. Classifier → Normalizer: Verify classified data normalizes correctly
3. Normalizer → Storage: Verify normalized documents persist correctly
4. Storage → Embedder: Verify embedder retrieves correct documents
5. Embedder → RAG: Verify RAG retrieves correct embeddings

**Performance Tests**:
- Crawl 100 URLs in parallel: < 5 minutes
- Classify 1000 documents: < 2 minutes
- Generate embeddings for 1000 documents: < 10 minutes
- Semantic search response time: < 500ms
- Report generation: < 5 seconds

**Test Environment**: Docker Compose with PostgreSQL, Qdrant, and all modules


## Performance Considerations

### Parallel Processing
- Use asyncio for concurrent URL crawling (up to 10 parallel workers)
- Implement task queue (Celery/Redis) for background processing
- Batch embedding generation (process 50 documents at once)
- Use connection pooling for database access

### Caching Strategy
- Cache crawler results for 24 hours (avoid re-crawling same URL)
- Cache embeddings (regenerate only if content changes)
- Cache common search queries (Redis with 1-hour TTL)
- Cache LLM responses for identical queries

### Database Optimization
- Index on: url, content_type, source_type, publish_date, language
- Partition normalized_documents table by month
- Use JSONB indexes for metadata queries
- Implement read replicas for query-heavy operations


### Vector Search Optimization
- Use HNSW index in Qdrant for fast approximate search
- Tune Qdrant parameters: m=16, ef_construct=100
- Implement query result caching
- Use payload filtering to reduce search space

### Resource Management
- Limit crawler memory usage (max 2GB per worker)
- Implement rate limiting for external APIs
- Use streaming for large file processing
- Implement graceful degradation under load

## Security Considerations

### Authentication & Authorization
- Use bcrypt for password hashing (cost factor 12)
- Implement JWT tokens with 1-hour expiration
- Enforce role-based access control at API level
- Log all authentication attempts


### Data Protection
- Encrypt sensitive data at rest (PostgreSQL encryption)
- Use TLS for all network communication
- Sanitize user inputs to prevent injection attacks
- Implement rate limiting to prevent abuse

### Crawler Security
- Run crawler in isolated Docker containers
- Use rotating user agents to avoid detection
- Implement request throttling per domain
- Respect robots.txt and rate limits
- Sandbox execution environment (no host access)

### API Security
- Implement API key authentication for external access
- Use CORS policies to restrict origins
- Validate all input parameters
- Implement request size limits
- Log all API access for audit trail

### Secrets Management
- Store credentials in environment variables
- Use secrets management service (AWS Secrets Manager, HashiCorp Vault)
- Rotate API keys regularly
- Never log sensitive information


## Dependencies

### Core Dependencies

**Python Libraries**:
- `crawl4ai` - Web crawling with stealth capabilities
- `playwright` - Browser automation
- `asyncio` - Asynchronous processing
- `fastapi` - API framework for admin panel and RAG interface
- `sqlalchemy` - PostgreSQL ORM
- `psycopg2` - PostgreSQL driver
- `qdrant-client` - Qdrant vector database client
- `sentence-transformers` - Embedding generation
- `transformers` - NLP models for entity extraction
- `spacy` - Named entity recognition
- `pytesseract` - OCR for images
- `PyPDF2` or `pdfplumber` - PDF text extraction
- `langdetect` - Language detection
- `celery` - Task queue for background processing
- `redis` - Caching and task queue backend
- `pydantic` - Data validation
- `python-jose` - JWT token handling
- `passlib` - Password hashing
- `httpx` - HTTP client for LLM APIs


**External Services**:
- PostgreSQL 15+ - Primary data storage
- Qdrant - Vector database for embeddings
- Redis - Caching and task queue
- LLM API (OpenAI, Anthropic, or local model) - Report generation
- Docker - Containerization

**Development Tools**:
- `pytest` - Unit testing
- `hypothesis` - Property-based testing
- `pytest-asyncio` - Async test support
- `black` - Code formatting
- `mypy` - Type checking
- `flake8` - Linting

### Infrastructure Requirements

**Minimum Production Setup**:
- 4 CPU cores, 16GB RAM for application server
- PostgreSQL: 2 CPU cores, 8GB RAM, 100GB SSD
- Qdrant: 2 CPU cores, 8GB RAM, 50GB SSD
- Redis: 1 CPU core, 2GB RAM
- Docker host for crawler isolation

**Recommended Production Setup**:
- 8 CPU cores, 32GB RAM for application server
- PostgreSQL: 4 CPU cores, 16GB RAM, 500GB SSD
- Qdrant: 4 CPU cores, 16GB RAM, 200GB SSD
- Redis: 2 CPU cores, 4GB RAM
- Load balancer for horizontal scaling
