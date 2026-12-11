"""
Wisdom Research Module - Raziel Relay LLM (Academic Autonomous Ingestion)
═══════════════════════════════════════════════════════════════════════════════

"The accumulation of knowledge is not wisdom. Wisdom is the ability to discern
truth from noise, signal from chaos, and to learn continuously from verifiable
sources." - Master Mandate, Fase 1

This module implements the Chamber of Wisdom's autonomous academic ingestion
system, capable of:
- Searching Google Scholar and ArXiv simultaneously
- Filtering for quality (Nivel A: prestigious universities, high citations)
- Storing knowledge in FAISS vector database for permanent learning
- Semantic retrieval using sentence transformers

═══════════════════════════════════════════════════════════════════════════════
"""

import os
import logging
from datetime import datetime
from typing import List, Dict, Any, Optional
import pickle

# Academic search libraries
from scholarly import scholarly
import arxiv

# Vector memory and embeddings
import faiss
import numpy as np
from sentence_transformers import SentenceTransformer

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [WISDOM-RESEARCH] %(levelname)s: %(message)s'
)
logger = logging.getLogger(__name__)


class WisdomResearch:
    """
    The Chamber of Wisdom - Autonomous Academic Knowledge Ingestion
    
    "As Hari Seldon gathered the Encyclopedia Galactica, we gather academic
    knowledge from the frontiers of human research. Each paper is a fragment
    of truth, each citation a vote of confidence, each abstract a window into
    discovery."
    
    The Master Mandate: "Learn autonomously, verify rigorously, remember eternally."
    """
    
    # Prestigious institutions for Nivel A filtering
    PRESTIGIOUS_INSTITUTIONS = [
        'MIT', 'Stanford', 'Harvard', 'Cambridge', 'Oxford', 'Berkeley',
        'Caltech', 'Princeton', 'Yale', 'ETH', 'Carnegie Mellon', 'Cornell',
        'Columbia', 'University of Toronto', 'Imperial College', 'UCL',
        'Google', 'Microsoft Research', 'DeepMind', 'OpenAI', 'Meta AI'
    ]
    
    def __init__(self, faiss_index_path: str = "wisdom_chamber_index.faiss",
                 metadata_path: str = "wisdom_chamber_metadata.pkl"):
        """
        Initialize the Wisdom Research Chamber
        
        "Every great library begins empty, but with the promise of infinite knowledge."
        
        Args:
            faiss_index_path: Path to save/load FAISS index
            metadata_path: Path to save/load paper metadata
        """
        self.faiss_index_path = faiss_index_path
        self.metadata_path = metadata_path
        
        # Initialize sentence transformer for embeddings
        logger.info("Loading sentence transformer model...")
        self.embedding_model = SentenceTransformer('all-MiniLM-L6-v2')  # Fast, efficient
        self.embedding_dimension = 384  # Dimension of all-MiniLM-L6-v2
        
        # Initialize or load FAISS index
        self.index = self._initialize_faiss_index()
        
        # Paper metadata storage (maps index -> paper data)
        self.paper_metadata: List[Dict[str, Any]] = self._load_metadata()
        
        self.search_count = 0
        self.initialization_time = datetime.now()
        
        logger.info("WisdomResearch initialized. The Chamber awaits knowledge.")
    
    def _initialize_faiss_index(self) -> faiss.IndexFlatL2:
        """
        Initialize or load FAISS index for vector similarity search
        
        "FAISS: Facebook AI Similarity Search - where vectors become memories,
        and memories become wisdom."
        
        Returns:
            faiss.IndexFlatL2: The vector index
        """
        if os.path.exists(self.faiss_index_path):
            logger.info(f"Loading existing FAISS index from {self.faiss_index_path}")
            index = faiss.read_index(self.faiss_index_path)
            logger.info(f"Loaded index with {index.ntotal} vectors")
            return index
        else:
            logger.info("Creating new FAISS index")
            # L2 distance (Euclidean) - suitable for normalized embeddings
            index = faiss.IndexFlatL2(self.embedding_dimension)
            return index
    
    def _load_metadata(self) -> List[Dict[str, Any]]:
        """
        Load paper metadata from disk
        
        "Metadata is the map to our memories."
        
        Returns:
            List[Dict[str, Any]]: Paper metadata
        """
        if os.path.exists(self.metadata_path):
            logger.info(f"Loading metadata from {self.metadata_path}")
            with open(self.metadata_path, 'rb') as f:
                metadata = pickle.load(f)
            logger.info(f"Loaded {len(metadata)} paper records")
            return metadata
        else:
            logger.info("No existing metadata found. Starting fresh.")
            return []
    
    def _save_index_and_metadata(self):
        """
        Persist FAISS index and metadata to disk
        
        "Knowledge saved is knowledge preserved for eternity."
        """
        logger.info(f"Saving FAISS index to {self.faiss_index_path}")
        faiss.write_index(self.index, self.faiss_index_path)
        
        logger.info(f"Saving metadata to {self.metadata_path}")
        with open(self.metadata_path, 'wb') as f:
            pickle.dump(self.paper_metadata, f)
        
        logger.info("[OK] Knowledge preserved to disk")
    
    def search_google_scholar(self, query: str, max_results: int = 5) -> List[Dict[str, Any]]:
        """
        Search Google Scholar for Academic Papers
        
        "Google Scholar: The Library of Alexandria of our time, digitized
        and democratized."
        
        Args:
            query: Search query
            max_results: Maximum results to return
            
        Returns:
            List of paper dictionaries
        """
        logger.info(f"Searching Google Scholar: '{query}'")
        papers = []
        
        try:
            search_query = scholarly.search_pubs(query)
            
            for i, result in enumerate(search_query):
                if i >= max_results:
                    break
                
                try:
                    # Extract paper information
                    paper = {
                        'title': result.get('bib', {}).get('title', 'N/A'),
                        'authors': result.get('bib', {}).get('author', []),
                        'year': result.get('bib', {}).get('pub_year', 'N/A'),
                        'abstract': result.get('bib', {}).get('abstract', ''),
                        'citations': result.get('num_citations', 0),
                        'url': result.get('pub_url', result.get('eprint_url', 'N/A')),
                        'venue': result.get('bib', {}).get('venue', 'N/A'),
                        'source': 'Google Scholar'
                    }
                    
                    # Quality scoring
                    paper['quality_score'] = self._calculate_quality_score(paper)
                    papers.append(paper)
                    
                except Exception as e:
                    logger.warning(f"Error extracting Scholar result: {e}")
                    continue
            
            logger.info(f"Found {len(papers)} papers from Google Scholar")
            
        except Exception as e:
            logger.error(f"Google Scholar search failed: {e}")
        
        return papers
    
    def search_arxiv(self, query: str, max_results: int = 5) -> List[Dict[str, Any]]:
        """
        Search ArXiv for Preprints and Research Papers
        
        "ArXiv: Where tomorrow's breakthroughs are published today."
        
        Args:
            query: Search query
            max_results: Maximum results to return
            
        Returns:
            List of paper dictionaries
        """
        logger.info(f"Searching ArXiv: '{query}'")
        papers = []
        
        try:
            search = arxiv.Search(
                query=query,
                max_results=max_results,
                sort_by=arxiv.SortCriterion.Relevance
            )
            
            for result in search.results():
                paper = {
                    'title': result.title,
                    'authors': [author.name for author in result.authors],
                    'year': result.published.year,
                    'abstract': result.summary,
                    'citations': 0,  # ArXiv doesn't provide citation counts
                    'url': result.entry_id,
                    'venue': 'ArXiv',
                    'categories': result.categories,
                    'source': 'ArXiv'
                }
                
                # Quality scoring
                paper['quality_score'] = self._calculate_quality_score(paper)
                papers.append(paper)
            
            logger.info(f"Found {len(papers)} papers from ArXiv")
            
        except Exception as e:
            logger.error(f"ArXiv search failed: {e}")
        
        return papers
    
    def _calculate_quality_score(self, paper: Dict[str, Any]) -> float:
        """
        Calculate Quality Score (Nivel A Filtering)
        
        "Not all papers are equal. Citations, institutions, and venues matter."
        
        The Master Mandate: "Prioritize quality over quantity. A single excellent
        paper is worth a thousand mediocre ones."
        
        Scoring criteria:
        - Base score: 50
        - High citations: +30 (>100 citations)
        - Medium citations: +20 (50-100 citations)
        - Low citations: +10 (10-50 citations)
        - Prestigious institution: +20
        - Recent publication: +10 (last 3 years)
        
        Args:
            paper: Paper dictionary
            
        Returns:
            Quality score (0-100)
        """
        score = 50.0
        
        # Citation bonus
        citations = paper.get('citations', 0)
        if citations > 100:
            score += 30
        elif citations > 50:
            score += 20
        elif citations > 10:
            score += 10
        
        # Prestigious institution check
        authors = paper.get('authors', [])
        venue = paper.get('venue', '')
        
        # Check if any author affiliated with prestigious institution
        for institution in self.PRESTIGIOUS_INSTITUTIONS:
            if any(institution.lower() in str(author).lower() for author in authors):
                score += 20
                break
            if institution.lower() in venue.lower():
                score += 20
                break
        
        # Recency bonus
        try:
            year = int(paper.get('year', 0))
            current_year = datetime.now().year
            if current_year - year <= 3:
                score += 10
        except:
            pass
        
        return min(score, 100.0)  # Cap at 100
    
    def search_academic_sources(self, query: str, max_results: int = 5) -> Dict[str, Any]:
        """
        Search Multiple Academic Sources Simultaneously
        
        "Dual search: Scholar for established knowledge, ArXiv for cutting edge."
        
        The Master Mandate: "Cast a wide net, but filter with precision."
        
        Args:
            query: Research query
            max_results: Maximum results per source
            
        Returns:
            Dictionary with combined results and statistics
        """
        logger.info(f"=== ACADEMIC SEARCH INITIATED ===")
        logger.info(f"Query: '{query}'")
        logger.info(f"Max results per source: {max_results}")
        
        # Parallel-ish search (could be made truly parallel with threading)
        scholar_papers = self.search_google_scholar(query, max_results)
        arxiv_papers = self.search_arxiv(query, max_results)
        
        # Combine and deduplicate by title similarity
        all_papers = scholar_papers + arxiv_papers
        all_papers = self._deduplicate_papers(all_papers)
        
        # Sort by quality score
        all_papers.sort(key=lambda x: x['quality_score'], reverse=True)
        
        # Filter for high quality (Nivel A: score >= 70)
        high_quality_papers = [p for p in all_papers if p['quality_score'] >= 70]
        
        # Store top papers in vector memory
        top_papers = all_papers[:max_results]
        self._add_to_memory(top_papers)
        
        self.search_count += 1
        
        result = {
            'query': query,
            'total_found': len(all_papers),
            'high_quality_count': len(high_quality_papers),
            'top_results': top_papers,
            'high_quality_results': high_quality_papers,
            'timestamp': datetime.now().isoformat(),
            'search_id': self.search_count
        }
        
        logger.info(f"=== SEARCH COMPLETE ===")
        logger.info(f"Total: {len(all_papers)} | High Quality: {len(high_quality_papers)}")
        logger.info(f"Stored {len(top_papers)} papers in memory")
        
        return result
    
    def _deduplicate_papers(self, papers: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Remove duplicate papers based on title similarity
        
        "The same truth should not be counted twice."
        
        Args:
            papers: List of papers
            
        Returns:
            Deduplicated list
        """
        seen_titles = set()
        unique_papers = []
        
        for paper in papers:
            title = paper.get('title', '').lower().strip()
            # Simple deduplication (could be improved with fuzzy matching)
            if title and title not in seen_titles:
                seen_titles.add(title)
                unique_papers.append(paper)
        
        logger.info(f"Deduplicated: {len(papers)} -> {len(unique_papers)} papers")
        return unique_papers
    
    def _add_to_memory(self, papers: List[Dict[str, Any]]):
        """
        Add Papers to FAISS Vector Memory
        
        "Knowledge ingested becomes knowledge remembered. The Chamber grows."
        
        Args:
            papers: List of papers to add
        """
        if not papers:
            return
        
        logger.info(f"Adding {len(papers)} papers to vector memory...")
        
        # Create embeddings for each paper (title + abstract)
        texts = []
        for paper in papers:
            text = f"{paper.get('title', '')} {paper.get('abstract', '')}"
            texts.append(text)
        
        # Generate embeddings
        embeddings = self.embedding_model.encode(texts, convert_to_numpy=True)
        
        # Normalize embeddings for better cosine similarity via L2 distance
        faiss.normalize_L2(embeddings)
        
        # Add to FAISS index
        self.index.add(embeddings)
        
        # Store metadata
        for paper in papers:
            paper['ingestion_time'] = datetime.now().isoformat()
            paper['search_id'] = self.search_count
            self.paper_metadata.append(paper)
        
        # Persist to disk
        self._save_index_and_metadata()
        
        logger.info(f"[OK] {len(papers)} papers added. Total in memory: {self.index.ntotal}")
    
    def retrieve_similar(self, query: str, k: int = 3) -> List[Dict[str, Any]]:
        """
        Retrieve Similar Papers from Memory using Semantic Search
        
        "Ask the Chamber a question, and it shall recall the most relevant wisdom."
        
        Args:
            query: Query text
            k: Number of results to return
            
        Returns:
            List of similar papers with similarity scores
        """
        if self.index.ntotal == 0:
            logger.warning("Memory is empty. No papers to retrieve.")
            return []
        
        logger.info(f"Semantic search: '{query}' (k={k})")
        
        # Generate query embedding
        query_embedding = self.embedding_model.encode([query], convert_to_numpy=True)
        faiss.normalize_L2(query_embedding)
        
        # Search FAISS index
        k = min(k, self.index.ntotal)  # Can't retrieve more than we have
        distances, indices = self.index.search(query_embedding, k)
        
        # Retrieve papers
        results = []
        for i, (distance, idx) in enumerate(zip(distances[0], indices[0])):
            if idx < len(self.paper_metadata):
                paper = self.paper_metadata[idx].copy()
                # Convert L2 distance to similarity (inverse)
                similarity = 1 / (1 + distance)
                paper['similarity'] = float(similarity)
                paper['rank'] = i + 1
                results.append(paper)
        
        logger.info(f"Retrieved {len(results)} similar papers")
        return results
    
    def get_memory_stats(self) -> Dict[str, Any]:
        """
        Get Statistics About the Wisdom Chamber
        
        "Metrics of memory, measures of wisdom accumulated."
        
        Returns:
            Dictionary with memory statistics
        """
        return {
            'total_documents': self.index.ntotal,
            'vector_dimension': self.embedding_dimension,
            'total_searches': self.search_count,
            'initialization_time': self.initialization_time.isoformat(),
            'last_update': self.paper_metadata[-1]['ingestion_time'] if self.paper_metadata else None,
            'embedding_model': 'all-MiniLM-L6-v2',
            'faiss_index_type': 'IndexFlatL2',
            'master_mandate': 'Autonomous Academic Ingestion - Fase 1 Active'
        }


# "Thus the Chamber of Wisdom stands ready—empty at first, but with each
# search, each paper, each fragment of knowledge, it grows. Like the
# Encyclopedia Galactica, it preserves the best of human understanding,
# indexed not by alphabets, but by meaning itself. The future of learning
# is not passive consumption, but active, autonomous ingestion of verified
# academic truth."
