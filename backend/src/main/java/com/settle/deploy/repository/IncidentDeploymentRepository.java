package com.settle.deploy.repository;

import com.settle.deploy.entity.IncidentDeployment;
import java.util.List;
import org.springframework.data.jpa.repository.JpaRepository;

public interface IncidentDeploymentRepository extends JpaRepository<IncidentDeployment, Long> {

	boolean existsByIncidentIdAndDeploymentId(Long incidentId, Long deploymentId);

	List<IncidentDeployment> findAllByIncidentId(Long incidentId);
}
