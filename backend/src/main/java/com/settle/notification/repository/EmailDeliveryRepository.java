package com.settle.notification.repository;

import com.settle.notification.entity.EmailDelivery;
import java.util.Optional;
import org.springframework.data.jpa.repository.JpaRepository;

public interface EmailDeliveryRepository extends JpaRepository<EmailDelivery, Long> {
	Optional<EmailDelivery> findByMessageId(String messageId);
}
