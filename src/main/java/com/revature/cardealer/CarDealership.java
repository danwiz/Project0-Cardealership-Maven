/**
 * 
 */
package com.revature.cardealer;

import java.io.*;
//import com.revature.service.UserLoginService;
import java.util.Scanner;

import com.revature.DAOService.DAOService;
import com.revature.DAOService.DataDAO;
import com.revature.service.*;

/**
 * @author danew
 *
 */
public class CarDealership {

	private static UserLoginService uls = new UserLoginService();
	private static CustomerLoginService cls = new CustomerLoginService();
	private static EmployeeLoginService els = new EmployeeLoginService();
	// private static AdminLoginService uls = new AdminLoginService();
	private static User customer = new User();
	private static User employee = new User();
	static Offer Carlot = new Offer();
	static Payments PaymentsDB= new Payments();
	
	DataDAO cDao = new DAOService();
	

	private static Scanner scan = new Scanner(System.in);

	public static void main(String[] args) {

		String option = "";

		do {
			System.out.println("Welcome: Car Dealership!!\n");
			System.out.println("[1] Register User");
			System.out.println("[2] Customer Login");
			System.out.println("[3] Employee Login");
			System.out.println("[4] Exit");
			System.out.println("[5] Admin features");

			option = scan.nextLine();
			performUserAction(option);
		} while (!"4".equals(option));

	}

	private static void performUserAction(String option) {

		switch (option) {
		case "1":
			System.out.println("Register customer (staff registration disabled)");
			customer = getUserInfo();
			try {
				new CustomerLoginService().registerUser(customer.getUsername(), customer.getPassword());
				System.out.println("Customer registration complete");
			} finally {
				customer.setPassword(null);
			}
			break;
		case "2":
			uls = new CustomerLoginService();
			User loginCredentials = getUserInfo();
			boolean accepted = uls.authenticateUser(loginCredentials);
			if (!accepted) {
				loginCredentials.setPassword(null);
				System.out.println("Authentication failed");
				break;
			}
			customer = new User();
			customer.setUsername(loginCredentials.getUsername());
			loginCredentials.setPassword(null);
			System.out.println("Welcome To The Dealership: \n");
			System.out.println("[1] View Car Lot");
			System.out.println("[2] View Cars Owned");
			System.out.println("[3] View Payments");
			System.out.println("\nSelect an option: ");
			option = scan.nextLine();
			// performUserAction(option);

			if (option.equals("1")) {

				Carlot.registerOffer("Honda ", "Accord ", 2017, 15000, "yes", 7); // Make, Model, year, Price, Avail, Qty
				Carlot.registerOffer("Chevy ", "Malibu ", 2020, 17456, "Yes", 4);
				Carlot.registerOffer("BMW   ", "4Series", 2016, 10456, "Yes", 6);
				Carlot.registerOffer("Toyota", "Corolla", 2014, 13456, "Yes", 3);
				// newOffer.getOffer();
				// System.out.println("Car:- Make: Honda Model:- Accord Year: 2018 Price: 15456
				// Avail: Yes Amt:7");
				// option = scan.nextLine();
				System.out.println("\n\n Enter Offer Number to Request Purchase:");
				option = scan.nextLine();

				int opt = Integer.parseInt(option);
				//customer.getUsername();
				System.out.println(opt);
				if (opt <= Carlot.offerDB.length)
					Carlot.setpOffer(customer.getUsername(), opt); // user.getUsername()

			} else if (option.equals("2")) {
				System.out.println(" Cars Owned:-  \n\n");

				((CustomerLoginService) uls).getCarsOwned();
				
				

			} else if (option.equals("3")) {

				System.out.println(" View Car Payments\n\n");

			}

			else {
				System.out.println("failure");
			}
			break;
		case "3":
			System.out.println("Employee access disabled until verified staff provisioning is implemented");
			break;
		case "4":
			System.out.println("goodbye");
			break;
		case "5":
			System.out.println("Administrator access disabled until trusted bootstrap is implemented");
			break;
		default:
			System.out.println("did not understand input");
			break;

		}
	}

	/* 1 */

	public static User getUserInfo() {
		User user = new User();
		System.out.println("Enter username:");
		user.setUsername(scan.nextLine());
		System.out.println("Enter password");
		user.setPassword(scan.nextLine());
		return user;
	}

	
	public void loadData() {
		
		//get data
		//remember to normalize object be saving the file. 
		cDao.readData("CarDealer"+".dat").getCustomerLoginService();
		
		
		//remember to normalize for eash Array
		
		
		  try { 
			  	FileInputStream fileIn = new FileInputStream("CarDealer"+".dat");
		  		ObjectInputStream in = new ObjectInputStream(fileIn); //customer= (User)
		  		in.readObject(); //customer= (User) in.readObject(); in.close();
		  		fileIn.close(); 
		  }catch(IOException i) 
		  { 
			  i.printStackTrace(); 
			  return;
		  }catch(ClassNotFoundException c) 
		  	{ 
			  System.out.println("Employee not found");
			  c.printStackTrace(); 
			  return; 
			 }
		 
		
		
	
	}
	
	public void saveData() {
		 		
		Data myData = new Data( cls, els, customer, employee, Carlot, PaymentsDB);
	
		cDao.createData(myData);
		
	}
	
	
	
	
	
	

	/*
	 * public static User getUserInfo(int u) {
	 * 
	 * 
	 * if (u==1) { Customer customer = new Customer();
	 * System.out.println("Enter username:"); customer.setUsername(scan.nextLine());
	 * System.out.println("Enter password"); customer.setPassword(scan.nextLine());
	 * return customer; } else if(u==2) { Employee employee = new Employee();
	 * System.out.println("Enter username:"); employee.setUsername(scan.nextLine());
	 * System.out.println("Enter password"); employee.setPassword(scan.nextLine());
	 * return employee; }
	 * 
	 * 
	 * }
	 * 
	 * 
	 * 
	 * public static Customer getCustomerInfo() { Customer customer = new
	 * Customer(); System.out.println("Enter username:");
	 * customer.setUsername(scan.nextLine()); System.out.println("Enter password");
	 * customer.setPassword(scan.nextLine()); return customer;
	 * 
	 * }
	 * 
	 * 
	 * public static Employee getEmployeeInfo() { Employee employee = new
	 * Employee(); System.out.println("Enter username:");
	 * employee.setUsername(scan.nextLine()); System.out.println("Enter password");
	 * employee.setPassword(scan.nextLine()); return employee; }
	 */

}
