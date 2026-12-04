<?php

namespace Tests\Feature;

use Illuminate\Foundation\Testing\RefreshDatabase;
use Tests\TestCase;

class StarsenderWebhookTest extends TestCase
{
    use RefreshDatabase;

    public function test_incoming_webhook_is_disabled_when_secret_is_empty(): void
    {
        config(['services.starsender.webhook_secret' => '']);

        $this->postJson('/api/webhooks/starsender', ['status' => 'test'])
            ->assertNotFound();
        $this->assertDatabaseCount('notifications', 0);
    }
}
