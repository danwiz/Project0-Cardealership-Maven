package com.revature.service;

import com.revature.cardealer.*;
import com.revature.DAOService.DAOService;
import com.revature.DAOService.DataDAO;



public class AdminLoginService extends UserLoginService{
	
	

	DataDAO cDao = new DAOService();
	
	@Override
	public boolean authenticateUser(User user) {
		// No trusted administrator bootstrap exists on this default branch.
		return false;
	}

	@Override
	public User registerUser(String username, String password) {
		throw new SecurityException("administrator provisioning requires a trusted operator bootstrap");
	}
	
	public void deleteAllUsers() {
		throw new SecurityException("administrator operation requires verified principal");
	}
	
	
	
	
	//mDao.createMap(myMap);
	 
	
} 