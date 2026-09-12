# Implementation Plan: Multi-Agent Intelligence Pipeline

## Overview

This implementation plan covers the development of a production-grade, modular multi-agent intelligence pipeline with 7 modules. Module 2 (Crawler Agent) is already implemented in guest_scanner.py and will be integrated into the pipeline. The system processes URLs through crawling, classification, normalization, storage, embedding generation, and provides a RAG-powered chatbot interface for intelligence analysis.

## Tasks

- [ ] 1. Set up project structure and infrastructure
  - Create directory structure for all 7 modules
  - Set up Python virtual environment and install core dependencies
  - Create docker-compose.yml for PostgreSQL, Qdrant, and Redis
  - Create .env.example file for configuration management
  - Set up logging configuration with structured logging
  - _Requirements: 14.6, 15.1, 15.2, 15.3_

- [ ] 2. Implement database schema and storage layer (Module 5)
  - [ ] 2.1 Create SQLAlchemy models for all database tables
    - Implement UserModel with bcrypt password hashing
    - Implement URLSubmissionModel with status tracking
    - Implement RawDataModel for crawler output storage
    - Implement NormalizedDocumentModel with JSONB fields
    - Add foreign key relationships and constraints
    - _Requirements: 6.1, 6.2, 6.3, 6.8, 6.9, 6.10, 14.1_

  - [ ] 2.2 Write property test for database schema validation
    - **Property 6: Content Type Validity**
    - **Validates: Requirements 6.9**

  - [ ] 2.3 Implement StorageInterface with CRUD operations
    - Implement store_raw_data() with transaction handling
    - Implement store_normalized_data() with validation
    - Implement get_document() with error handling
    - Implement query_documents() with filtering and pagination
    - Implement update_status() with status transition validation
    - Add connection pooling configuration (minimum 5 connections)
    - _Requirements: 6.1, 6.2, 6.4, 6.5, 6.6, 6.7, 12.3_

  - [ ] 2.4 Write property test for storage round-trip consistency
    - **Property 9: Storage Round-Trip**
    - **Validates: Requirements 6.4**

  - [ ] 2.5 Create database migration scripts
    - Create Alembic migration for initial schema
    - Add indexes on url, content_type, source_type, publish_date, language
    - Add JSONB indexes for metadata queries
    - _Requirements: 13.6_

  - [ ] 2.6 Write unit tests for storage layer
    - Test CRUD operations with valid and invalid data
    - Test foreign key constraint enforcement
    - Test transaction rollback on errors
    - Test query filtering and pagination
    - _Requirements: 6.7_

- [ ] 3. Integrate existing crawler agent (Module 2)
  - [ ] 3.1 Refactor guest_scanner.py into modular CrawlerInterface
    - Extract crawl logic into CrawlerInterface.crawl() method
    - Extract network intelligence into separate function
    - Create CrawlerResult dataclass matching design specification
    - Add async/await support for pipeline integration
    - _Requirements: 3.1, 3.2, 3.4_

  - [ ] 3.2 Implement crawler configuration and rate limiting
    - Add configurable timeout (default 30 seconds)
    - Implement rate limiting (1 request per second per domain)
    - Add rotating user agent support
    - Implement exponential backoff retry logic (3 attempts maximum)
    - _Requirements: 3.5, 3.6, 3.7, 11.6_

  - [ ] 3.3 Write property test for crawler retry behavior
    - **Property 20: Crawler Retry Behavior**
    - **Validates: Requirements 11.6**

  - [ ] 3.4 Write unit tests for crawler agent
    - Test successful crawl with valid URL
    - Test failed crawl with timeout
    - Test failed crawl with invalid URL
    - Test network intelligence gathering
    - Test screenshot capture
    - _Requirements: 3.2, 3.3, 3.5_

- [ ] 4. Implement classification agent (Module 3)
  - [ ] 4.1 Create ClassificationInterface with content type detection
    - Implement classify() method with MIME type detection
    - Add HTML pattern detection for SOCIAL_MEDIA, NEWS_ARTICLE, BLOG_POST
    - Implement confidence scoring for each content type
    - Create ClassifiedData dataclass with all required fields
    - _Requirements: 4.1, 4.2, 4.3, 4.4, 4.5, 4.6, 4.7, 4.8, 4.10_

  - [ ] 4.2 Implement language detection and metadata extraction
    - Add detect_language() using langdetect library
    - Implement extract_metadata() for each content type
    - Handle edge cases (empty content, corrupted data)
    - _Requirements: 4.9_

  - [ ] 4.3 Write property test for content type validity
    - **Property 6: Content Type Validity**
    - **Validates: Requirements 6.9**

  - [ ] 4.4 Write unit tests for classification agent
    - Test classification for all supported content types
    - Test confidence scoring accuracy
    - Test language detection correctness
    - Test UNKNOWN classification for ambiguous content
    - _Requirements: 4.8_

- [ ] 5. Checkpoint - Ensure all tests pass
  - Ensure all tests pass, ask the user if questions arise.

- [ ] 6. Implement JSON normalizer (Module 4)
  - [ ] 6.1 Create NormalizerInterface with content transformation
    - Implement normalize() method for all content types
    - Add PDF text extraction using pdfplumber
    - Add image OCR using pytesseract
    - Add video metadata extraction
    - Add HTML content extraction with BeautifulSoup
    - Create NormalizedDocument dataclass with schema validation
    - _Requirements: 5.1, 5.2, 5.3, 5.4, 5.5, 5.7, 5.9_

  - [ ] 6.2 Implement named entity recognition
    - Add extract_entities() using spaCy
    - Extract PERSON, ORG, LOC, DATE entities
    - Ensure no overlapping entities in results
    - _Requirements: 5.6, 5.8_

  - [ ] 6.3 Write property test for entity non-overlap
    - **Property 10: Entity Non-Overlap**
    - **Validates: Requirements 5.8**

  - [ ] 6.4 Write unit tests for JSON normalizer
    - Test normalization for all content types
    - Test entity extraction accuracy
    - Test schema validation
    - Test edge cases (empty content, corrupted PDFs)
    - _Requirements: 5.9_

- [ ] 7. Implement embedding generator and Qdrant integration (Module 6)
  - [ ] 7.1 Create EmbeddingInterface with vector generation
    - Implement generate_embedding() using sentence-transformers
    - Configure embedding model (all-MiniLM-L6-v2 or similar)
    - Ensure consistent vector dimensions (384 or 768)
    - Implement deterministic embedding generation
    - _Requirements: 7.1, 7.2, 7.7_

  - [ ] 7.2 Implement Qdrant storage and retrieval
    - Implement store_embedding() with metadata payload
    - Create Qdrant collection with HNSW index configuration
    - Implement batch_generate_embeddings() for up to 50 documents
    - Add error handling and retry logic for failed embeddings
    - Update embedding_generated flag in PostgreSQL
    - _Requirements: 7.3, 7.4, 7.5, 7.6, 7.8_

  - [ ] 7.3 Implement semantic search functionality
    - Implement semantic_search() with query embedding generation
    - Add filter support for content_type, source_type, language
    - Ensure results sorted by relevance score (descending)
    - Validate all scores are between 0.0 and 1.0
    - Optimize for <500ms response time
    - _Requirements: 8.1, 8.2, 8.3, 8.4, 8.5, 8.6, 8.7, 8.8_

  - [ ] 7.4 Write property test for embedding dimension consistency
    - **Property 7: Embedding Dimension Consistency**
    - **Validates: Requirements 7.2**

  - [ ] 7.5 Write property test for embedding determinism
    - **Property 8: Embedding Determinism**
    - **Validates: Requirements 7.7**

  - [ ] 7.6 Write property test for search result ordering
    - **Property 5: Search Result Ordering**
    - **Validates: Requirements 8.3**

  - [ ] 7.7 Write property test for score range validity
    - **Property 11: Score Range Validity**
    - **Validates: Requirements 8.6**

  - [ ] 7.8 Write unit tests for embedding generator
    - Test embedding generation consistency
    - Test batch processing efficiency
    - Test Qdrant storage and retrieval
    - Test semantic search with various queries
    - _Requirements: 7.7, 8.8_

- [ ] 8. Checkpoint - Ensure all tests pass
  - Ensure all tests pass, ask the user if questions arise.

- [ ] 9. Implement RAG chatbot and report generator (Module 7)
  - [ ] 9.1 Create RAGInterface with conversational capabilities
    - Implement chat() method with conversation history support
    - Implement retrieve_context() using semantic search
    - Integrate with LLM API (OpenAI/Anthropic/local model)
    - Add error handling for LLM service unavailability
    - Implement fallback response with retrieved documents
    - Ensure <5 second response time
    - _Requirements: 9.1, 9.2, 9.3, 9.4, 9.5, 9.6, 9.7_

  - [ ] 9.2 Implement analytical report generation
    - Implement generate_report() with semantic search (up to 25 documents)
    - Fetch full document content from PostgreSQL
    - Generate report with summary, key_findings, forward_looking_insights
    - Calculate confidence_score based on source relevance
    - Add source citations with document_id, title, url, publish_date, relevance_score
    - Validate all cited sources exist in database
    - Apply filters to semantic search
    - Ensure <5 second generation time
    - Handle insufficient data scenario
    - _Requirements: 10.1, 10.2, 10.3, 10.4, 10.5, 10.6, 10.7, 10.8, 10.9_

  - [ ] 9.3 Write property test for report source validity
    - **Property 12: Report Source Validity**
    - **Validates: Requirements 10.5**

  - [ ] 9.4 Write property test for score range validity in reports
    - **Property 11: Score Range Validity**
    - **Validates: Requirements 10.6**

  - [ ] 9.5 Write unit tests for RAG chatbot
    - Test chat message processing
    - Test context retrieval accuracy
    - Test report generation completeness
    - Test source citation correctness
    - Test conversation history management
    - Test LLM service failure handling
    - _Requirements: 9.5, 9.6_

- [ ] 10. Implement admin panel and authentication (Module 1)
  - [ ] 10.1 Create AdminPanelInterface with user authentication
    - Implement authenticate_user() with bcrypt password verification
    - Generate JWT tokens with 1-hour expiration
    - Create User dataclass with role information
    - Add authentication logging (username, timestamp, outcome)
    - _Requirements: 1.1, 1.2, 1.6, 14.7, 15.4_

  - [ ] 10.2 Implement role-based access control
    - Add authorization checks for regular users (own submissions only)
    - Add authorization checks for superusers (all submissions)
    - Implement check_access() helper function
    - _Requirements: 1.3, 1.4_

  - [ ] 10.3 Write property test for role-based access control
    - **Property 4: Role-Based Access Control**
    - **Validates: Requirements 1.3, 1.4**

  - [ ] 10.4 Write property test for password security
    - **Property 14: Password Security**
    - **Validates: Requirements 1.5, 14.1**

  - [ ] 10.5 Implement URL submission interface
    - Implement submit_urls() with batch support (up to 100 URLs)
    - Add URL validation (reject invalid URLs)
    - Create URLSubmission records with status "pending"
    - Associate submissions with user_id
    - Add submissions to task queue
    - _Requirements: 2.1, 2.2, 2.3, 2.4, 2.5_

  - [ ] 10.6 Write property test for submission ownership
    - **Property 13: Submission Ownership**
    - **Validates: Requirements 2.3**

  - [ ] 10.7 Write property test for input validation
    - **Property 17: Input Validation**
    - **Validates: Requirements 2.2**

  - [ ] 10.6 Implement submission status tracking
    - Implement get_submission_status() with error messages
    - Implement list_submissions() with filtering
    - Add dashboard endpoints for submission counts by status
    - Add dashboard endpoints for processing times by stage
    - _Requirements: 2.6, 15.5, 15.6_

  - [ ] 10.7 Write unit tests for admin panel
    - Test authentication with valid/invalid credentials
    - Test role-based access control enforcement
    - Test URL submission validation
    - Test batch submission
    - Test status tracking accuracy
    - _Requirements: 1.1, 1.2, 2.2_

- [ ] 11. Checkpoint - Ensure all tests pass
  - Ensure all tests pass, ask the user if questions arise.

- [ ] 12. Implement pipeline orchestration
  - [ ] 12.1 Create main pipeline processing function
    - Implement process_url_submission() orchestrating all modules
    - Add status updates at each pipeline stage
    - Implement error handling for each stage
    - Add transaction rollback on failures
    - Ensure raw_data, normalized_document, and embedding records created
    - _Requirements: 11.1, 11.2, 11.7, 11.8, 11.9_

  - [ ] 12.2 Implement task queue with Celery
    - Configure Celery with Redis backend
    - Create task workers for URL processing
    - Implement parallel processing (up to 10 concurrent workers)
    - Add task retry logic with exponential backoff
    - _Requirements: 11.6, 12.1_

  - [ ] 12.3 Write property test for pipeline completeness
    - **Property 1: Pipeline Completeness**
    - **Validates: Requirements 11.7, 11.8**

  - [ ] 12.4 Write property test for referential integrity
    - **Property 2: Referential Integrity**
    - **Validates: Requirements 6.3**

  - [ ] 12.5 Write property test for embedding consistency
    - **Property 3: Embedding Consistency**
    - **Validates: Requirements 7.8, 8.5**

  - [ ] 12.6 Write property test for status transition validity
    - **Property 15: Status Transition Validity**
    - **Validates: Requirements 6.6, 11.1, 11.7**

  - [ ] 12.7 Write property test for error logging completeness
    - **Property 18: Error Logging Completeness**
    - **Validates: Requirements 11.9, 15.3**

  - [ ] 12.8 Write integration tests for pipeline
    - Test end-to-end URL submission to storage
    - Test parallel processing of batch URLs
    - Test error handling at each stage
    - Test retry logic for failures
    - _Requirements: 11.2, 11.3, 11.6_

- [ ] 13. Implement caching layer
  - [ ] 13.1 Configure Redis caching
    - Set up Redis connection with connection pooling
    - Implement cache key generation for crawler results
    - Implement cache key generation for embeddings
    - Implement cache key generation for search queries
    - Implement cache key generation for LLM responses
    - _Requirements: 13.1, 13.2, 13.3, 13.4_

  - [ ] 13.2 Add caching to crawler agent
    - Cache crawler results with 24-hour TTL
    - Check cache before crawling
    - Return cached results when available
    - _Requirements: 13.1, 13.5_

  - [ ] 13.3 Add caching to embedding generator
    - Cache embeddings with content hash as key
    - Regenerate only when content changes
    - _Requirements: 13.2, 13.5_

  - [ ] 13.4 Add caching to RAG chatbot
    - Cache search query results with 1-hour TTL
    - Cache LLM responses for identical queries
    - _Requirements: 13.3, 13.4, 13.5_

  - [ ] 13.5 Write property test for cache consistency
    - **Property 16: Cache Consistency**
    - **Validates: Requirements 13.1, 13.3, 13.5**

  - [ ] 13.6 Write unit tests for caching layer
    - Test cache hit/miss scenarios
    - Test TTL expiration
    - Test cache invalidation
    - _Requirements: 13.5_

- [ ] 14. Implement security features
  - [ ] 14.1 Add input sanitization and validation
    - Sanitize all user inputs to prevent SQL injection
    - Validate API input parameters against expected types
    - Implement request size limits (10MB for file uploads)
    - _Requirements: 14.3, 14.8, 14.9_

  - [ ] 14.2 Implement rate limiting
    - Add rate limiting (100 requests per minute per user)
    - Add request throttling per domain for crawler
    - _Requirements: 14.4, 3.7_

  - [ ] 14.3 Configure TLS and secure communication
    - Configure TLS for all network communication
    - Set up CORS policies for API endpoints
    - _Requirements: 14.2_

  - [ ] 14.4 Implement secrets management
    - Move all credentials to environment variables
    - Create .env.example with placeholder values
    - Add validation for required environment variables
    - _Requirements: 14.6_

  - [ ] 14.5 Configure Docker security for crawler
    - Ensure crawler runs in isolated containers
    - Remove host filesystem access from containers
    - Add security options to docker-compose.yml
    - _Requirements: 14.5_

  - [ ] 14.6 Write unit tests for security features
    - Test input sanitization
    - Test rate limiting enforcement
    - Test authentication token expiration
    - _Requirements: 14.3, 14.4_

- [ ] 15. Checkpoint - Ensure all tests pass
  - Ensure all tests pass, ask the user if questions arise.

- [ ] 16. Implement monitoring and health checks
  - [ ] 16.1 Add health check endpoints
    - Create health check for PostgreSQL connection
    - Create health check for Qdrant connection
    - Create health check for Redis connection
    - Create health check for LLM API availability
    - Add alerting for failed health checks
    - _Requirements: 15.7, 15.8_

  - [ ] 16.2 Implement comprehensive logging
    - Log all URL submissions with user_id, timestamp, source_type
    - Log all pipeline stage transitions
    - Log all errors with severity, component, message, stack trace
    - Log all authentication attempts
    - Configure structured logging (JSON format)
    - _Requirements: 15.1, 15.2, 15.3, 15.4_

  - [ ] 16.3 Write property test for authentication logging
    - **Property 19: Authentication Logging**
    - **Validates: Requirements 14.7, 15.4**

  - [ ] 16.4 Write unit tests for monitoring
    - Test health check endpoints
    - Test logging output format
    - Test log filtering by severity
    - _Requirements: 15.7_

- [ ] 17. Create API endpoints with FastAPI
  - [ ] 17.1 Create authentication endpoints
    - POST /auth/login - User authentication
    - POST /auth/register - User registration (superuser only)
    - GET /auth/me - Get current user info
    - _Requirements: 1.1, 1.2_

  - [ ] 17.2 Create URL submission endpoints
    - POST /submissions - Submit batch of URLs
    - GET /submissions/{id} - Get submission status
    - GET /submissions - List user submissions with filters
    - _Requirements: 2.1, 2.5, 2.6_

  - [ ] 17.3 Create search and query endpoints
    - POST /search - Semantic search
    - POST /chat - Chat with RAG chatbot
    - POST /reports - Generate analytical report
    - _Requirements: 8.1, 9.1, 10.1_

  - [ ] 17.4 Create monitoring endpoints
    - GET /health - Overall system health
    - GET /health/postgres - PostgreSQL health
    - GET /health/qdrant - Qdrant health
    - GET /health/redis - Redis health
    - GET /dashboard/stats - Dashboard statistics
    - _Requirements: 15.5, 15.6, 15.7_

  - [ ] 17.5 Write integration tests for API endpoints
    - Test authentication flow
    - Test URL submission and status tracking
    - Test search and chat functionality
    - Test report generation
    - Test health check endpoints
    - _Requirements: 1.1, 2.1, 8.1, 9.1, 10.1_

- [ ] 18. Performance optimization
  - [ ] 18.1 Optimize database queries
    - Add database indexes (already in migration)
    - Implement query result pagination
    - Add database query logging for slow queries
    - _Requirements: 13.6_

  - [ ] 18.2 Optimize batch processing
    - Implement batch embedding generation (50 documents)
    - Add parallel processing for classification
    - Optimize Qdrant HNSW index parameters (m=16, ef_construct=100)
    - _Requirements: 12.2, 12.3, 12.4, 12.5, 12.6_

  - [ ] 18.3 Write performance tests
    - Test crawling 100 URLs in <5 minutes
    - Test classifying 1000 documents in <2 minutes
    - Test generating embeddings for 1000 documents in <10 minutes
    - Test semantic search response time <500ms
    - Test report generation <5 seconds
    - _Requirements: 12.4, 12.5, 12.6, 8.8, 10.8_

- [ ] 19. Create deployment configuration
  - [ ] 19.1 Create production docker-compose.yml
    - Configure PostgreSQL with persistent volumes
    - Configure Qdrant with persistent volumes
    - Configure Redis with persistence
    - Add application service with environment variables
    - Add Celery worker service
    - _Requirements: 14.6_

  - [ ] 19.2 Create Dockerfile for application
    - Multi-stage build for optimized image size
    - Install all Python dependencies
    - Copy application code
    - Set up non-root user for security
    - _Requirements: 14.5_

  - [ ] 19.3 Create deployment documentation
    - Document environment variable configuration
    - Document database migration process
    - Document scaling recommendations
    - Document backup and recovery procedures

- [ ] 20. Final integration and testing
  - [ ] 20.1 Run full end-to-end integration tests
    - Test complete pipeline from URL submission to report generation
    - Test error scenarios and recovery
    - Test concurrent processing with multiple users
    - Verify all correctness properties hold
    - _Requirements: 11.1, 11.2, 11.3, 11.7, 11.8_

  - [ ] 20.2 Run performance benchmarks
    - Benchmark crawler throughput
    - Benchmark classification speed
    - Benchmark embedding generation speed
    - Benchmark search latency
    - Benchmark report generation time
    - _Requirements: 12.4, 12.5, 12.6, 8.8, 10.8_

  - [ ] 20.3 Security audit
    - Verify password hashing implementation
    - Verify JWT token security
    - Verify input sanitization
    - Verify rate limiting
    - Verify Docker isolation
    - _Requirements: 14.1, 14.2, 14.3, 14.4, 14.5_

- [ ] 21. Final checkpoint - Ensure all tests pass
  - Ensure all tests pass, ask the user if questions arise.

## Notes

- Tasks marked with `*` are optional and can be skipped for faster MVP
- Module 2 (Crawler Agent) is already implemented in guest_scanner.py and needs integration
- Each task references specific requirements for traceability
- Checkpoints ensure incremental validation throughout development
- Property tests validate universal correctness properties from the design document
- Unit tests validate specific examples and edge cases
- Integration tests validate end-to-end workflows
- Performance tests ensure system meets specified benchmarks
- All modules are designed to be independently editable, replaceable, and testable
