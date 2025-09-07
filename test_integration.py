#!/usr/bin/env python3
"""
Comprehensive End-to-End Integration Testing for NextContact

This script tests the complete pipeline from audio upload to final analysis
and webhook delivery, ensuring all components work together seamlessly.

Features:
- Full pipeline testing with real API calls
- Edge case testing for error scenarios
- Performance benchmarking
- Database integrity verification
- Webhook integration validation
- Multi-threaded processing verification

Usage:
    python test_integration.py [--base-url URL] [--verbose] [--benchmark]
"""

import asyncio
import json
import argparse
import time
import tempfile
import os
from typing import Dict, Any, List, Tuple
import aiohttp
import logging
from datetime import datetime
import statistics


# Configure logging
def setup_logging(verbose: bool = False):
    """Setup logging configuration"""
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            logging.StreamHandler(),
            logging.FileHandler(f'integration_test_{datetime.now().strftime("%Y%m%d_%H%M%S")}.log')
        ]
    )

logger = logging.getLogger(__name__)


class IntegrationTester:
    """Main class for running comprehensive integration tests"""
    
    def __init__(self, base_url: str = "http://localhost:8000"):
        self.base_url = base_url
        self.test_results = []
        self.performance_metrics = []
        self.created_conversations = []
    
    async def run_full_test_suite(self, benchmark: bool = False) -> Dict[str, Any]:
        """
        Runs the complete integration test suite
        
        Returns:
            Dict containing test results and metrics
        """
        logger.info("🚀 Starting NextContact Full Integration Test Suite")
        start_time = time.time()
        
        # Test 1: Health Check and API Availability
        await self.test_health_check()
        
        # Test 2: Basic Pipeline Test
        await self.test_basic_pipeline()
        
        # Test 3: Error Handling and Edge Cases
        await self.test_error_scenarios()
        
        # Test 4: Webhook Integration
        await self.test_webhook_integration()
        
        # Test 5: Performance Testing (if benchmark enabled)
        if benchmark:
            await self.test_performance_benchmarks()
        
        # Test 6: Database Consistency
        await self.test_database_consistency()
        
        # Test 7: Multi-threaded Processing
        await self.test_concurrent_processing()
        
        # Cleanup
        await self.cleanup_test_data()
        
        total_time = time.time() - start_time
        
        # Generate final report
        report = self.generate_test_report(total_time)
        
        logger.info(f"✅ Integration test suite completed in {total_time:.2f} seconds")
        return report
    
    async def test_health_check(self):
        """Test 1: Verify all API endpoints are accessible"""
        logger.info("Test 1: Health Check and API Availability")
        
        endpoints_to_test = [
            ("/health", "GET"),
            ("/", "GET"),
        ]
        
        async with aiohttp.ClientSession() as session:
            for endpoint, method in endpoints_to_test:
                try:
                    async with session.request(method, f"{self.base_url}{endpoint}") as response:
                        if response.status == 200:
                            self.record_test_result("Health Check", endpoint, "PASS", f"Status: {response.status}")
                            logger.info(f"✅ {endpoint} - Available")
                        else:
                            self.record_test_result("Health Check", endpoint, "FAIL", f"Status: {response.status}")
                            logger.error(f"❌ {endpoint} - Unavailable (Status: {response.status})")
                            
                except Exception as e:
                    self.record_test_result("Health Check", endpoint, "ERROR", str(e))
                    logger.error(f"❌ {endpoint} - Error: {str(e)}")
    
    async def test_basic_pipeline(self):
        """Test 2: Complete pipeline from upload to analysis completion"""
        logger.info("Test 2: Basic Pipeline Test")
        
        try:
            # Create test audio URL (using a real small audio file)
            test_audio_url = "https://www.soundjay.com/misc/sounds/bell-ringing-05.wav"
            
            # Step 1: Upload audio
            conversation_id = await self.upload_test_audio(test_audio_url)
            
            if not conversation_id:
                self.record_test_result("Basic Pipeline", "Upload", "FAIL", "Failed to upload audio")
                return
            
            self.created_conversations.append(conversation_id)
            
            # Step 2: Start transcription
            transcription_success = await self.start_transcription(conversation_id)
            
            if not transcription_success:
                self.record_test_result("Basic Pipeline", "Transcription", "FAIL", "Failed to start transcription")
                return
            
            # Step 3: Monitor processing
            completion_success = await self.monitor_processing(conversation_id)
            
            if completion_success:
                self.record_test_result("Basic Pipeline", "Full Pipeline", "PASS", f"Conversation {conversation_id}")
                logger.info(f"✅ Basic pipeline test completed successfully for conversation {conversation_id}")
            else:
                self.record_test_result("Basic Pipeline", "Full Pipeline", "FAIL", "Processing did not complete")
                
        except Exception as e:
            self.record_test_result("Basic Pipeline", "Full Pipeline", "ERROR", str(e))
            logger.error(f"❌ Basic pipeline test error: {str(e)}")
    
    async def test_error_scenarios(self):
        """Test 3: Error handling and edge cases"""
        logger.info("Test 3: Error Handling and Edge Cases")
        
        error_scenarios = [
            ("Invalid audio URL", "https://invalid-url-that-does-not-exist.com/audio.wav"),
            ("Non-existent conversation status", f"{self.base_url}/api/status/99999"),
            ("Malformed webhook URL", "not-a-valid-url"),
        ]
        
        async with aiohttp.ClientSession() as session:
            for scenario_name, test_input in error_scenarios:
                try:
                    if scenario_name == "Invalid audio URL":
                        # Test invalid audio URL upload
                        upload_data = {"audio_url": test_input}
                        async with session.post(f"{self.base_url}/api/upload", json=upload_data) as response:
                            result = await response.json()
                            
                            # We expect this to fail gracefully
                            if not result.get("success"):
                                self.record_test_result("Error Handling", scenario_name, "PASS", "Graceful failure")
                                logger.info(f"✅ {scenario_name} - Handled gracefully")
                            else:
                                self.record_test_result("Error Handling", scenario_name, "FAIL", "Should have failed")
                                logger.error(f"❌ {scenario_name} - Should have failed but didn't")
                    
                    elif scenario_name == "Non-existent conversation status":
                        # Test non-existent conversation
                        async with session.get(test_input) as response:
                            result = await response.json()
                            
                            if not result.get("success") or "not found" in result.get("error", "").lower():
                                self.record_test_result("Error Handling", scenario_name, "PASS", "Proper 404 handling")
                                logger.info(f"✅ {scenario_name} - Proper error response")
                            else:
                                self.record_test_result("Error Handling", scenario_name, "FAIL", "Improper error handling")
                                logger.error(f"❌ {scenario_name} - Improper error handling")
                    
                    elif scenario_name == "Malformed webhook URL":
                        # Test malformed webhook URL
                        test_data = {"webhook_url": test_input}
                        async with session.post(f"{self.base_url}/api/test-webhook", json=test_data) as response:
                            # Should return validation error
                            if response.status >= 400:
                                self.record_test_result("Error Handling", scenario_name, "PASS", "Validation error")
                                logger.info(f"✅ {scenario_name} - Proper validation")
                            else:
                                self.record_test_result("Error Handling", scenario_name, "FAIL", "No validation")
                                logger.error(f"❌ {scenario_name} - Missing validation")
                    
                except Exception as e:
                    self.record_test_result("Error Handling", scenario_name, "ERROR", str(e))
                    logger.error(f"❌ {scenario_name} - Unexpected error: {str(e)}")
    
    async def test_webhook_integration(self):
        """Test 4: Webhook integration functionality"""
        logger.info("Test 4: Webhook Integration")
        
        try:
            # Start a simple webhook receiver
            webhook_port = 8091
            webhook_url = f"http://localhost:{webhook_port}/webhook"
            
            # Test webhook endpoint validation
            async with aiohttp.ClientSession() as session:
                test_data = {"webhook_url": "http://httpbin.org/post"}  # Using httpbin as test endpoint
                
                async with session.post(f"{self.base_url}/api/test-webhook", json=test_data) as response:
                    result = await response.json()
                    
                    if result.get("success"):
                        self.record_test_result("Webhook Integration", "Endpoint Test", "PASS", "Webhook reachable")
                        logger.info("✅ Webhook endpoint test passed")
                    else:
                        self.record_test_result("Webhook Integration", "Endpoint Test", "FAIL", result.get("error"))
                        logger.error(f"❌ Webhook endpoint test failed: {result.get('error')}")
                        
        except Exception as e:
            self.record_test_result("Webhook Integration", "Endpoint Test", "ERROR", str(e))
            logger.error(f"❌ Webhook integration test error: {str(e)}")
    
    async def test_performance_benchmarks(self):
        """Test 5: Performance benchmarking"""
        logger.info("Test 5: Performance Benchmarks")
        
        benchmark_tests = [
            ("API Response Time", self.benchmark_api_response_time),
            ("Upload Performance", self.benchmark_upload_performance),
            ("Status Check Performance", self.benchmark_status_performance),
        ]
        
        for test_name, test_func in benchmark_tests:
            try:
                metrics = await test_func()
                self.performance_metrics.append({
                    "test": test_name,
                    "metrics": metrics,
                    "timestamp": datetime.utcnow().isoformat()
                })
                logger.info(f"✅ {test_name} benchmark completed")
                
            except Exception as e:
                logger.error(f"❌ {test_name} benchmark error: {str(e)}")
    
    async def test_database_consistency(self):
        """Test 6: Database consistency and data integrity"""
        logger.info("Test 6: Database Consistency")
        
        try:
            # Test conversation retrieval consistency
            if self.created_conversations:
                conversation_id = self.created_conversations[0]
                
                async with aiohttp.ClientSession() as session:
                    # Get conversation details
                    async with session.get(f"{self.base_url}/api/conversation/{conversation_id}") as response:
                        if response.status == 200:
                            result = await response.json()
                            
                            if result.get("success") and result.get("data"):
                                self.record_test_result("Database Consistency", "Data Retrieval", "PASS", "Data accessible")
                                logger.info("✅ Database consistency check passed")
                            else:
                                self.record_test_result("Database Consistency", "Data Retrieval", "FAIL", "Data inconsistent")
                                logger.error("❌ Database consistency check failed")
                        else:
                            self.record_test_result("Database Consistency", "Data Retrieval", "FAIL", f"Status: {response.status}")
                            
        except Exception as e:
            self.record_test_result("Database Consistency", "Data Retrieval", "ERROR", str(e))
            logger.error(f"❌ Database consistency test error: {str(e)}")
    
    async def test_concurrent_processing(self):
        """Test 7: Multi-threaded and concurrent processing"""
        logger.info("Test 7: Concurrent Processing")
        
        try:
            # Create multiple upload tasks simultaneously
            concurrent_uploads = 3
            upload_tasks = []
            
            for i in range(concurrent_uploads):
                task = self.upload_test_audio(f"https://www.soundjay.com/misc/sounds/bell-ringing-0{i%5 + 1}.wav")
                upload_tasks.append(task)
            
            # Execute uploads concurrently
            results = await asyncio.gather(*upload_tasks, return_exceptions=True)
            
            successful_uploads = [r for r in results if isinstance(r, int)]
            
            if len(successful_uploads) >= concurrent_uploads // 2:
                self.record_test_result("Concurrent Processing", "Multi-Upload", "PASS", f"{len(successful_uploads)}/{concurrent_uploads} successful")
                logger.info(f"✅ Concurrent processing test passed: {len(successful_uploads)}/{concurrent_uploads} successful")
                
                # Add to cleanup list
                self.created_conversations.extend(successful_uploads)
            else:
                self.record_test_result("Concurrent Processing", "Multi-Upload", "FAIL", f"Only {len(successful_uploads)}/{concurrent_uploads} successful")
                logger.error(f"❌ Concurrent processing test failed: only {len(successful_uploads)}/{concurrent_uploads} successful")
                
        except Exception as e:
            self.record_test_result("Concurrent Processing", "Multi-Upload", "ERROR", str(e))
            logger.error(f"❌ Concurrent processing test error: {str(e)}")
    
    # Helper methods
    
    async def upload_test_audio(self, audio_url: str) -> int:
        """Upload test audio and return conversation ID"""
        try:
            async with aiohttp.ClientSession() as session:
                upload_data = {"audio_url": audio_url}
                
                async with session.post(f"{self.base_url}/api/upload", json=upload_data) as response:
                    result = await response.json()
                    
                    if result.get("success") and result.get("data", {}).get("conversation_id"):
                        return result["data"]["conversation_id"]
                    else:
                        logger.error(f"Upload failed: {result.get('error')}")
                        return None
                        
        except Exception as e:
            logger.error(f"Upload error: {str(e)}")
            return None
    
    async def start_transcription(self, conversation_id: int) -> bool:
        """Start transcription for a conversation"""
        try:
            async with aiohttp.ClientSession() as session:
                async with session.post(f"{self.base_url}/api/transcribe/{conversation_id}") as response:
                    result = await response.json()
                    return result.get("success", False)
                    
        except Exception as e:
            logger.error(f"Transcription start error: {str(e)}")
            return False
    
    async def monitor_processing(self, conversation_id: int, timeout: int = 180) -> bool:
        """Monitor processing until completion or timeout"""
        start_time = time.time()
        
        async with aiohttp.ClientSession() as session:
            while time.time() - start_time < timeout:
                try:
                    async with session.get(f"{self.base_url}/api/status/{conversation_id}") as response:
                        result = await response.json()
                        
                        if result.get("success"):
                            status_data = result.get("data", {})
                            status = status_data.get("status")
                            
                            if status == "completed":
                                logger.info(f"Processing completed for conversation {conversation_id}")
                                return True
                            elif status == "error":
                                logger.error(f"Processing failed for conversation {conversation_id}")
                                return False
                            
                            # Log progress
                            progress = status_data.get("progress", 0) * 100
                            logger.debug(f"Conversation {conversation_id} progress: {progress:.1f}%")
                
                except Exception as e:
                    logger.error(f"Status check error: {str(e)}")
                
                await asyncio.sleep(5)
        
        logger.error(f"Timeout waiting for conversation {conversation_id} completion")
        return False
    
    async def benchmark_api_response_time(self) -> Dict[str, float]:
        """Benchmark API response times"""
        response_times = []
        
        async with aiohttp.ClientSession() as session:
            for _ in range(10):
                start = time.time()
                async with session.get(f"{self.base_url}/health") as response:
                    await response.json()
                end = time.time()
                response_times.append((end - start) * 1000)  # Convert to milliseconds
        
        return {
            "avg_response_time_ms": statistics.mean(response_times),
            "min_response_time_ms": min(response_times),
            "max_response_time_ms": max(response_times),
            "samples": len(response_times)
        }
    
    async def benchmark_upload_performance(self) -> Dict[str, float]:
        """Benchmark upload performance"""
        upload_times = []
        test_url = "https://www.soundjay.com/misc/sounds/bell-ringing-05.wav"
        
        for _ in range(5):
            start = time.time()
            conversation_id = await self.upload_test_audio(test_url)
            end = time.time()
            
            if conversation_id:
                upload_times.append((end - start) * 1000)
                self.created_conversations.append(conversation_id)
        
        if upload_times:
            return {
                "avg_upload_time_ms": statistics.mean(upload_times),
                "min_upload_time_ms": min(upload_times),
                "max_upload_time_ms": max(upload_times),
                "samples": len(upload_times)
            }
        else:
            return {"error": "No successful uploads"}
    
    async def benchmark_status_performance(self) -> Dict[str, float]:
        """Benchmark status check performance"""
        if not self.created_conversations:
            return {"error": "No conversations to check"}
        
        status_times = []
        conversation_id = self.created_conversations[0]
        
        async with aiohttp.ClientSession() as session:
            for _ in range(10):
                start = time.time()
                async with session.get(f"{self.base_url}/api/status/{conversation_id}") as response:
                    await response.json()
                end = time.time()
                status_times.append((end - start) * 1000)
        
        return {
            "avg_status_time_ms": statistics.mean(status_times),
            "min_status_time_ms": min(status_times),
            "max_status_time_ms": max(status_times),
            "samples": len(status_times)
        }
    
    async def cleanup_test_data(self):
        """Clean up test data (optional, for production testing)"""
        logger.info("Cleaning up test data...")
        # In a real scenario, you might want to delete test conversations
        # For now, we'll just log the created conversation IDs
        if self.created_conversations:
            logger.info(f"Created test conversations: {self.created_conversations}")
    
    def record_test_result(self, category: str, test_name: str, status: str, details: str):
        """Record a test result"""
        self.test_results.append({
            "category": category,
            "test": test_name,
            "status": status,
            "details": details,
            "timestamp": datetime.utcnow().isoformat()
        })
    
    def generate_test_report(self, total_time: float) -> Dict[str, Any]:
        """Generate comprehensive test report"""
        passed = len([r for r in self.test_results if r["status"] == "PASS"])
        failed = len([r for r in self.test_results if r["status"] == "FAIL"])
        errors = len([r for r in self.test_results if r["status"] == "ERROR"])
        total = len(self.test_results)
        
        report = {
            "summary": {
                "total_tests": total,
                "passed": passed,
                "failed": failed,
                "errors": errors,
                "success_rate": (passed / total * 100) if total > 0 else 0,
                "total_time_seconds": total_time
            },
            "test_results": self.test_results,
            "performance_metrics": self.performance_metrics,
            "created_conversations": self.created_conversations,
            "timestamp": datetime.utcnow().isoformat()
        }
        
        return report
    
    def print_test_report(self, report: Dict[str, Any]):
        """Print formatted test report"""
        summary = report["summary"]
        
        print("\n" + "="*70)
        print("NEXTCONTACT INTEGRATION TEST REPORT")
        print("="*70)
        
        print(f"Total Tests: {summary['total_tests']}")
        print(f"✅ Passed: {summary['passed']}")
        print(f"❌ Failed: {summary['failed']}")
        print(f"⚠️  Errors: {summary['errors']}")
        print(f"Success Rate: {summary['success_rate']:.1f}%")
        print(f"Total Time: {summary['total_time_seconds']:.2f} seconds")
        
        print("\n" + "-"*70)
        print("DETAILED RESULTS")
        print("-"*70)
        
        for result in self.test_results:
            status_symbol = "✅" if result["status"] == "PASS" else "❌" if result["status"] == "FAIL" else "⚠️"
            print(f"{status_symbol} {result['category']} - {result['test']}: {result['status']}")
            if result["details"]:
                print(f"   Details: {result['details']}")
        
        if self.performance_metrics:
            print("\n" + "-"*70)
            print("PERFORMANCE METRICS")
            print("-"*70)
            
            for metric in self.performance_metrics:
                print(f"📊 {metric['test']}:")
                for key, value in metric['metrics'].items():
                    if isinstance(value, (int, float)):
                        print(f"   {key}: {value:.2f}")
                    else:
                        print(f"   {key}: {value}")
        
        print("="*70)


async def main():
    """Main function for running integration tests"""
    parser = argparse.ArgumentParser(description='NextContact Integration Testing Suite')
    parser.add_argument('--base-url', type=str, default='http://localhost:8000', 
                       help='Base URL of NextContact API')
    parser.add_argument('--verbose', action='store_true', 
                       help='Enable verbose logging')
    parser.add_argument('--benchmark', action='store_true', 
                       help='Enable performance benchmarking')
    parser.add_argument('--output', type=str, 
                       help='Save test report to JSON file')
    
    args = parser.parse_args()
    
    # Setup logging
    setup_logging(args.verbose)
    
    # Create tester and run tests
    tester = IntegrationTester(base_url=args.base_url)
    report = await tester.run_full_test_suite(benchmark=args.benchmark)
    
    # Print report
    tester.print_test_report(report)
    
    # Save to file if requested
    if args.output:
        with open(args.output, 'w', encoding='utf-8') as f:
            json.dump(report, f, indent=2, ensure_ascii=False)
        logger.info(f"Test report saved to {args.output}")


if __name__ == "__main__":
    asyncio.run(main())