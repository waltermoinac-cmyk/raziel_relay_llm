"""
Test Script - Wisdom Research Chamber
═══════════════════════════════════════════════════════════════════════════════

"Science is a way of thinking much more than it is a body of knowledge."
                                                        - Carl Sagan

Testing the Autonomous Academic Ingestion capabilities of Raziel Relay LLM.

The Master Mandate: "Knowledge without verification is mere belief."
═══════════════════════════════════════════════════════════════════════════════
"""

from research.wisdom_research import WisdomResearch
from datetime import datetime


def main():
    """
    Field Test: Multi-Agent Systems Formal Verification
    
    "Every test is an opportunity to learn. Every search is a quest for truth."
    """
    print("═" * 80)
    print("WISDOM RESEARCH CHAMBER - FIELD TEST")
    print("═" * 80)
    print("\nInitializing Wisdom Research System...")
    print("Loading FAISS vector memory...")
    print("Preparing academic search engines...\n")
    
    # Initialize the research system
    researcher = WisdomResearch()
    
    # Define the research query
    query = "Formal verification of multi-agent systems"
    print("─" * 80)
    print(f"RESEARCH QUERY: {query}")
    print("─" * 80)
    print("\nSearching academic databases...")
    print("  → Google Scholar (via scholarly)")
    print("  → ArXiv (preprints and papers)")
    print("\n")
    
    # Execute the search
    results = researcher.search_academic_sources(query, max_results=5)
    
    # Display results
    print("═" * 80)
    print("SEARCH RESULTS")
    print("═" * 80)
    print(f"\nTotal sources found: {results['total_found']}")
    print(f"High-quality sources (Nivel A): {results['high_quality_count']}")
    print(f"Search timestamp: {results['timestamp']}")
    
    # Show top 3 results
    print("\n" + "─" * 80)
    print("TOP 3 ACADEMIC SOURCES (Stored in Wisdom Chamber)")
    print("─" * 80)
    
    for i, paper in enumerate(results['top_results'][:3], 1):
        print(f"\n[{i}] {paper['title']}")
        print(f"    Authors: {', '.join(paper['authors'][:3])}{'...' if len(paper['authors']) > 3 else ''}")
        print(f"    Year: {paper.get('year', 'N/A')}")
        print(f"    Citations: {paper.get('citations', 'N/A')}")
        print(f"    Quality Score: {paper.get('quality_score', 0):.2f}/100")
        print(f"    Source: {paper['source']}")
        if paper.get('abstract'):
            abstract_preview = paper['abstract'][:200] + "..." if len(paper['abstract']) > 200 else paper['abstract']
            print(f"    Abstract: {abstract_preview}")
    
    # Show vector memory stats
    print("\n" + "═" * 80)
    print("VECTOR MEMORY STATUS")
    print("═" * 80)
    memory_stats = researcher.get_memory_stats()
    print(f"Total documents stored: {memory_stats['total_documents']}")
    print(f"Vector dimension: {memory_stats['vector_dimension']}")
    print(f"Memory initialization: {memory_stats['initialization_time']}")
    print(f"Last update: {memory_stats['last_update']}")
    
    # Test retrieval
    print("\n" + "─" * 80)
    print("TESTING SEMANTIC RETRIEVAL")
    print("─" * 80)
    test_query = "What are the challenges in verifying multi-agent behavior?"
    print(f"\nQuery: \"{test_query}\"")
    print("\nRetrieving most relevant documents from memory...\n")
    
    retrieved = researcher.retrieve_similar(test_query, k=2)
    for i, doc in enumerate(retrieved, 1):
        print(f"[{i}] {doc['title']} (similarity: {doc['similarity']:.3f})")
    
    print("\n" + "═" * 80)
    print("FIELD TEST COMPLETE")
    print("═" * 80)
    print("\nThe Wisdom Chamber now holds verified academic knowledge.")
    print("All sources have been vetted for quality and stored in vector memory.")
    print("\n\"Knowledge preserved is knowledge empowered.\" - Master Mandate\n")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"\n[FAIL] Test failed: {str(e)}")
        import traceback
        traceback.print_exc()
