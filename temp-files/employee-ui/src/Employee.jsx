import { useState } from 'react';
import axios from 'axios';
export default function Employee(){
    const [employees, setEmployees] = useState([]);
    const [loading, setLoading] = useState(false);
    const [error, setError] = useState('');

    const onbuttonclick = async() => {
        setLoading(true);
        setError('');
        try {
            const response = await axios.get("https://dummyjson.com/users");
            setEmployees(response.data.users);
        } catch {
            setError('Unable to load employees. Please try again.');
        } finally {
            setLoading(false);
        }
    };
    return (
        <main className="employees">
            <div className="employees-heading">
                <h1>Employees</h1>
                <button onClick={onbuttonclick} disabled={loading}>
                    {loading ? 'Loading...' : 'Load employees'}
                </button>
            </div>
            {error && <p role="alert">{error}</p>}
            <div className="table-container">
                <table>
                    <thead>
                        <tr>
                            <th scope="col">ID</th>
                            <th scope="col">First name</th>
                            <th scope="col">Last name</th>
                            <th scope="col">Username</th>
                            <th scope="col">Email</th>
                            <th scope="col">Phone</th>
                            <th scope="col">Company</th>
                        </tr>
                    </thead>
                    <tbody>
                        {employees.map(emp => (
                            <tr key={emp.id}>
                                <td>{emp.id}</td>
                                <td>{emp.firstName}</td>
                                <td>{emp.lastName}</td>
                                <td>{emp.username}</td>
                                <td>{emp.email}</td>
                                <td>{emp.phone}</td>
                                <td>{emp.company?.name || '-'}</td>
                            </tr>
                        ))}
                    </tbody>
                </table>
            </div>
        </main>
    )

}