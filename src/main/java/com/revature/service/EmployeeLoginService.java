package com.revature.service;

import com.revature.cardealer.User;

//import com.revature.cardealer.Employee;


public class EmployeeLoginService extends UserLoginService{


	@Override
	public boolean authenticateUser(User user) {
		// Staff identity is not provisionable by this legacy training console.
		return false;
	}

	@Override
	public User registerUser(String username, String password) {
		throw new SecurityException("employee provisioning requires a verified administrator");
	}
		
		
		
	}


